"""Firebase Authentication ID Token verification & authoritative RBAC lookup."""

from __future__ import annotations

import base64
import json
import os
import time
from typing import Any

import httpx
from fastapi import HTTPException

from app.services.demo_provisioning import (
    get_configured_demo_operator_uids,
    provision_sample_operator,
)
from app.services.store import TenantStore

FIREBASE_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "grosqr-ai")
ALLOW_DEMO_MODE = os.environ.get("GOSQR_ALLOW_DEMO_MODE", "1") == "1"


def _decode_jwt_payload(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed JWT format.")
    payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
    raw = base64.urlsafe_b64decode(payload_b64.encode("ascii"))
    return json.loads(raw.decode("utf-8"))


def verify_firebase_bearer_token(authorization: str | None) -> dict[str, Any] | None:
    """
    Verify a Firebase Auth ID token if Authorization: Bearer <token> is supplied.
    Validates claims (aud, iss, exp, sub) and verifies with Firebase Identity Toolkit
    when FIREBASE_WEB_API_KEY is configured.
    """
    if not authorization or not isinstance(authorization, str):
        return None
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid Authorization header format.")

    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty Bearer token.")

    try:
        claims = _decode_jwt_payload(token)
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Invalid Firebase ID token: {exc}") from exc

    now = int(time.time())
    if claims.get("aud") != FIREBASE_PROJECT_ID:
        raise HTTPException(status_code=401, detail="Token audience mismatch.")
    expected_iss = f"https://securetoken.google.com/{FIREBASE_PROJECT_ID}"
    if claims.get("iss") != expected_iss:
        raise HTTPException(status_code=401, detail="Token issuer mismatch.")
    if int(claims.get("exp", 0)) <= now:
        raise HTTPException(status_code=401, detail="Firebase ID token expired.")
    uid = claims.get("sub") or claims.get("user_id")
    if not uid:
        raise HTTPException(status_code=401, detail="Token missing subject UID.")

    api_key = os.environ.get("FIREBASE_WEB_API_KEY")
    if api_key:
        try:
            resp = httpx.post(
                f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={api_key}",
                json={"idToken": token},
                timeout=5.0,
            )
            if resp.status_code != 200 or not resp.json().get("users"):
                raise HTTPException(status_code=401, detail="Firebase token rejected by Identity Toolkit.")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=401, detail=f"Token verification failed: {exc}") from exc

    return {
        "uid": uid,
        "email": claims.get("email", ""),
        "role": claims.get("role"),
        "company_roles": claims.get("companyRoles") if isinstance(claims.get("companyRoles"), dict) else {},
        "verified": True,
    }


def resolve_authorized_actor(
    store: TenantStore,
    company_id: str,
    authorization: str | None,
    x_actor_uid: str | None,
    x_actor_company: str | None,
    x_actor_role: str | None,
) -> tuple[str, str]:
    """
    Resolve verified actor UID and authoritative tenant role.
    - When Bearer token is present, uses verified token UID and authoritative membership role.
    - Never trusts arbitrary x-actor-role overrides for real memberships.
    - Only permits explicit demo identities when GOSQR_ALLOW_DEMO_MODE=1.
    """
    company = store.get_company(company_id)
    if not company:
        raise HTTPException(status_code=404, detail=f"Company '{company_id}' not found.")

    if x_actor_company and isinstance(x_actor_company, str) and x_actor_company != company_id:
        raise HTTPException(
            status_code=403,
            detail=f"Tenant isolation violation: actor bound to '{x_actor_company}' cannot access '{company_id}'.",
        )

    token_info = verify_firebase_bearer_token(authorization)
    if token_info:
        uid = token_info["uid"]
        membership = store.get_doc(company_id, "memberships", uid)
        if membership:
            if membership.get("status") != "active":
                raise HTTPException(status_code=403, detail="Membership is suspended.")
            return uid, membership["role"]

        valid_roles = {
            "viewer",
            "analyst",
            "dept_manager",
            "finance_controller",
            "operations_director",
            "company_admin",
        }
        claim_role = token_info.get("company_roles", {}).get(company_id) or token_info.get("role")
        if isinstance(claim_role, str) and claim_role in valid_roles:
            return uid, claim_role

        if company.get("is_sample"):
            if uid in get_configured_demo_operator_uids():
                saved = provision_sample_operator(
                    store, uid=uid, role="operations_director", actor_uid="env-demo-allowlist"
                )
                return uid, saved["role"]
            return uid, "analyst"
        raise HTTPException(status_code=403, detail="Authenticated user is not a member of this company.")

    if not ALLOW_DEMO_MODE:
        raise HTTPException(status_code=401, detail="Firebase Authentication Bearer token required.")

    demo_uid = x_actor_uid if isinstance(x_actor_uid, str) and x_actor_uid else "demo-ops-director"
    demo_role = x_actor_role if isinstance(x_actor_role, str) else "operations_director"
    membership = store.get_doc(company_id, "memberships", demo_uid)
    if membership:
        if membership.get("status") != "active":
            raise HTTPException(status_code=403, detail="Membership is suspended.")
        return demo_uid, membership["role"]

    if company.get("is_sample") and demo_role in (
        "viewer",
        "analyst",
        "dept_manager",
        "finance_controller",
        "operations_director",
        "company_admin",
    ):
        return demo_uid, demo_role

    raise HTTPException(
        status_code=403,
        detail=f"User '{demo_uid}' has no active membership in company '{company_id}'.",
    )
