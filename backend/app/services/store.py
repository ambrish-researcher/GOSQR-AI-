"""Tenant-isolated enterprise data store (local JSON persistence + optional Firestore sync)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from app.models.domain import AuditLog, utc_now_iso

TENANT_COLLECTIONS = (
    "memberships",
    "departments",
    "data_sources",
    "integrations",
    "ingestion_jobs",
    "documents",
    "finance_records",
    "infrastructure_assets",
    "datacenters",
    "gpu_inventory",
    "workloads",
    "suppliers",
    "purchase_orders",
    "customers",
    "service_commitments",
    "dependencies",
    "security_policies",
    "access_events",
    "incidents",
    "impact_assessments",
    "recovery_plans",
    "decisions",
    "approvals",
    "actions",
    "simulation_runs",
    "verification_results",
    "audit_logs",
)


class TenantStore:
    """Thread-safe, company-isolated store with optional file persistence."""

    def __init__(self, data_file: str | Path | None = None) -> None:
        self._lock = RLock()
        default_path = Path(__file__).resolve().parents[2] / "data" / "gosqr_store.json"
        self._data_file = Path(data_file) if data_file else default_path
        self._state: dict[str, Any] = {
            "companies": {},
            "users": {},
            "tenants": {},
        }
        self._load()

    def _load(self) -> None:
        if self._data_file.exists():
            try:
                raw = json.loads(self._data_file.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._state["companies"] = raw.get("companies", {})
                    self._state["users"] = raw.get("users", {})
                    self._state["tenants"] = raw.get("tenants", {})
            except (OSError, json.JSONDecodeError):
                pass

    def _persist(self) -> None:
        if os.environ.get("GOSQR_EPHEMERAL_STORE") == "1":
            return
        self._data_file.parent.mkdir(parents=True, exist_ok=True)
        self._data_file.write_text(
            json.dumps(self._state, indent=2, default=str),
            encoding="utf-8",
        )

    def _ensure_tenant(self, company_id: str) -> dict[str, dict[str, dict[str, Any]]]:
        tenants = self._state["tenants"]
        if company_id not in tenants:
            tenants[company_id] = {col: {} for col in TENANT_COLLECTIONS}
        else:
            for col in TENANT_COLLECTIONS:
                tenants[company_id].setdefault(col, {})
        return tenants[company_id]

    def reset_company(self, company_id: str) -> None:
        with self._lock:
            self._state["tenants"][company_id] = {col: {} for col in TENANT_COLLECTIONS}
            self._persist()

    def get_company(self, company_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._state["companies"].get(company_id)

    def list_companies(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._state["companies"].values())

    def upsert_company(self, company: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            cid = company["company_id"]
            self._state["companies"][cid] = company
            self._ensure_tenant(cid)
            self._persist()
            return company

    def list_collection(self, company_id: str, collection: str) -> list[dict[str, Any]]:
        if collection not in TENANT_COLLECTIONS:
            raise ValueError(f"Unsupported tenant collection: {collection}")
        with self._lock:
            tenant = self._ensure_tenant(company_id)
            return list(tenant[collection].values())

    def get_doc(self, company_id: str, collection: str, doc_id: str) -> dict[str, Any] | None:
        if collection not in TENANT_COLLECTIONS:
            raise ValueError(f"Unsupported tenant collection: {collection}")
        with self._lock:
            tenant = self._ensure_tenant(company_id)
            return tenant[collection].get(doc_id)

    def put_doc(
        self,
        company_id: str,
        collection: str,
        doc_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        if collection not in TENANT_COLLECTIONS:
            raise ValueError(f"Unsupported tenant collection: {collection}")
        doc_company_id = payload.get("company_id")
        if doc_company_id is not None and doc_company_id != company_id:
            raise PermissionError(
                f"Tenant isolation violation: payload company_id={doc_company_id} != {company_id}"
            )
        with self._lock:
            tenant = self._ensure_tenant(company_id)
            record = {**payload, "company_id": company_id}
            tenant[collection][doc_id] = record
            self._persist()
            return record

    def clear_collection(self, company_id: str, collection: str) -> None:
        if collection not in TENANT_COLLECTIONS:
            raise ValueError(f"Unsupported tenant collection: {collection}")
        with self._lock:
            tenant = self._ensure_tenant(company_id)
            tenant[collection] = {}
            self._persist()

    def append_audit_log(
        self,
        company_id: str,
        actor_uid: str,
        actor_role: str,
        action: str,
        resource_type: str,
        resource_id: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        log_id = f"log-{uuid4().hex[:10]}"
        entry = AuditLog(
            log_id=log_id,
            company_id=company_id,
            actor_uid=actor_uid,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            timestamp=utc_now_iso(),
        ).model_dump()
        return self.put_doc(company_id, "audit_logs", log_id, entry)


store = TenantStore()
