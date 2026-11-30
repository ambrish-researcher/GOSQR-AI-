"""Server-side controlled sample-workspace role provisioning for GOSQR AI."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from app.models.domain import Membership, TenantRole
from app.services.seed_nexus import NEXUS_COMPANY_ID
from app.services.store import TenantStore

ALLOWED_SAMPLE_PROVISION_ROLES: set[TenantRole] = {"operations_director", "company_admin"}


def load_backend_env_local() -> None:
    """Load key=value pairs from backend/.env.local into os.environ if not already set."""
    env_path = Path(__file__).resolve().parents[2] / ".env.local"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def get_configured_demo_operator_uids() -> set[str]:
    load_backend_env_local()
    raw = os.environ.get("GOSQR_DEMO_OPERATOR_UIDS", "")
    return {item.strip() for item in raw.split(",") if item.strip()}


def provision_sample_operator(
    target_store: TenantStore,
    uid: str,
    role: TenantRole = "operations_director",
    actor_uid: str = "server-provisioner",
) -> dict[str, Any]:
    """
    Upsert an authorized membership for a configured demo operator on nexus-tech
    WITHOUT deleting or resetting existing incidents, strategies, or approvals.
    """
    company = target_store.get_company(NEXUS_COMPANY_ID)
    if not company or not company.get("is_sample"):
        raise PermissionError("Sample operator provisioning is restricted to the Nexus sample company.")
    if role not in ALLOWED_SAMPLE_PROVISION_ROLES:
        raise ValueError(f"Unsupported demo operator role: {role}")
    if not uid or not uid.strip():
        raise ValueError("UID must be non-empty.")

    membership = Membership(
        uid=uid.strip(),
        company_id=NEXUS_COMPANY_ID,
        role=role,
        departments=[
            "finance",
            "infrastructure",
            "procurement",
            "research_development",
            "customer_operations",
        ],
        status="active",
    ).model_dump()
    saved = target_store.put_doc(NEXUS_COMPANY_ID, "memberships", uid.strip(), membership)
    target_store.append_audit_log(
        company_id=NEXUS_COMPANY_ID,
        actor_uid=actor_uid,
        actor_role="system",
        action="DEMO_OPERATOR_PROVISIONED",
        resource_type="membership",
        resource_id=uid.strip(),
        details={"role": role},
    )
    return saved


def sync_configured_demo_operators(target_store: TenantStore) -> list[str]:
    """Ensure every UID in GOSQR_DEMO_OPERATOR_UIDS has an active operations_director membership."""
    provisioned: list[str] = []
    if not target_store.get_company(NEXUS_COMPANY_ID):
        return provisioned
    for uid in sorted(get_configured_demo_operator_uids()):
        existing = target_store.get_doc(NEXUS_COMPANY_ID, "memberships", uid)
        if not existing or existing.get("role") != "operations_director" or existing.get("status") != "active":
            provision_sample_operator(target_store, uid, role="operations_director")
            provisioned.append(uid)
    return provisioned
