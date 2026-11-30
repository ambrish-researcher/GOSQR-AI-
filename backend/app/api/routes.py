"""FastAPI REST endpoints with strict tenant isolation and RBAC enforcement."""

from __future__ import annotations

import base64
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.models.domain import (
    Company,
    DepartmentConfig,
    DepartmentDomain,
    Membership,
    ProvenanceMeta,
    SeverityLevel,
    utc_now_iso,
)
from app.services.approval_execution_engine import (
    decide_approval,
    execute_approved_plan,
    submit_for_approval,
)
from app.services.auth_verifier import resolve_authorized_actor, verify_firebase_bearer_token
from app.services.demo_provisioning import provision_sample_operator
from app.services.dependency_engine import get_graph_payload, traverse_downstream
from app.services.ingestion import commit_ingestion, preview_ingestion
from app.services.intelligence_engine import generate_recovery_plan, run_investigation_and_impact
from app.services.monitoring_engine import (
    configure_monitoring_mode,
    control_monitoring,
    get_monitoring_state,
    process_monitoring_event,
)
from app.services.problem_intake_engine import create_user_problem
from app.services.seed_nexus import NEXUS_COMPANY_ID, seed_nexus_technologies
from app.services.simulation_engine import (
    capture_metrics_snapshot,
    control_simulation,
    inject_crisis,
)
from app.services.store import TENANT_COLLECTIONS, store
from app.services.verification_engine import verify_simulation_recovery

router = APIRouter(prefix="/api/v1")

ALL_DOMAINS: list[tuple[DepartmentDomain, str, bool]] = [
    ("finance", "Finance", True),
    ("infrastructure", "Infrastructure", True),
    ("procurement", "Procurement", True),
    ("research_development", "AI Research", True),
    ("customer_operations", "Customer Operations", True),
    ("hr", "Human Resources", False),
    ("sales", "Sales", False),
    ("supply_chain", "Supply Chain", False),
    ("it_operations", "Technology & IT Operations", False),
    ("security_compliance", "Security & Compliance", False),
]


def _verify_tenant_access(
    company_id: str,
    x_actor_uid: str,
    x_actor_company: str | None,
    x_actor_role: str,
    authorization: str | None = None,
) -> tuple[str, str]:
    """Enforce Firebase ID token verification (when Bearer supplied) and company-level tenant isolation."""
    return resolve_authorized_actor(
        store=store,
        company_id=company_id,
        authorization=authorization,
        x_actor_uid=x_actor_uid,
        x_actor_company=x_actor_company,
        x_actor_role=x_actor_role,
    )


class CreateCompanyRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    industry: str = Field(min_length=2, max_length=120)
    size: str = Field(default="250-1000 employees")
    locations: list[str] = Field(default_factory=lambda: ["New York, US"])
    admin_name: str = Field(min_length=2, max_length=100)
    admin_email: str = Field(min_length=5, max_length=150)
    departments: list[DepartmentDomain] = Field(
        default_factory=lambda: [
            "finance",
            "infrastructure",
            "procurement",
            "research_development",
            "customer_operations",
        ]
    )


class IngestionPreviewRequest(BaseModel):
    file_name: str
    content_base64: str
    target_collection: str
    field_mapping: dict[str, str] | None = None


class IngestionCommitRequest(BaseModel):
    file_name: str
    file_format: str
    target_collection: str
    records: list[dict[str, Any]]
    total_rows: int
    duplicate_rows: int
    errors: list[str] = Field(default_factory=list)


class LiveEventRequest(BaseModel):
    department: DepartmentDomain
    event_type: str
    severity: SeverityLevel = "medium"
    entity_id: str
    description: str


class DepartmentUpdateRequest(BaseModel):
    lead_name: str | None = None
    integration_status: str | None = None
    data_coverage_pct: float | None = None


class CrisisInjectionRequest(BaseModel):
    trigger_power_disruption: bool = True
    trigger_gpu_delay: bool = True
    trigger_security_misconfig: bool = True
    severity: SeverityLevel = "high"


class SimulationControlRequest(BaseModel):
    command: str


class SubmitApprovalRequest(BaseModel):
    plan_id: str
    strategy_id: str
    risk_tier: SeverityLevel = "high"


class DecideApprovalRequest(BaseModel):
    decision: str
    rationale: str = ""


class ExecutePlanRequest(BaseModel):
    approval_id: str
    idempotency_key: str | None = None


class MonitoringControlRequest(BaseModel):
    command: str


class MonitoringModeRequest(BaseModel):
    mode: str
    interval_seconds: int = 15


class MonitoringIngestRequest(BaseModel):
    event_id: str | None = None
    idempotency_key: str | None = None
    data_origin: str = "external_connected"
    department: DepartmentDomain = "infrastructure"
    entity_id: str = "dc-austin-1"
    event_type: str = "external_telemetry"
    metrics: dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class CreateProblemRequest(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=5, max_length=2000)
    department: DepartmentDomain = "infrastructure"
    severity: SeverityLevel = "high"
    entity_id: str | None = None
    category_override: str | None = None
    current_metric: float | None = None
    expected_metric: float | None = None
    source_mode: str = "simulated"
    evidence_note: str | None = None


@router.get("/companies")
def list_companies() -> dict[str, Any]:
    return {"companies": store.list_companies()}


@router.post("/companies")
def create_company(
    body: CreateCompanyRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    token_info = verify_firebase_bearer_token(authorization)
    creator_uid = token_info["uid"] if token_info else (
        x_actor_uid if isinstance(x_actor_uid, str) and x_actor_uid else "demo-admin"
    )
    slug = "".join(c.lower() if c.isalnum() else "-" for c in body.name).strip("-")
    company_id = f"{slug[:24]}-{uuid4().hex[:6]}"
    company = Company(
        company_id=company_id,
        name=body.name,
        industry=body.industry,
        size=body.size,
        locations=body.locations,
        admin_name=body.admin_name,
        admin_email=body.admin_email,
        onboarding_completed=True,
        is_sample=False,
    ).model_dump()
    store.upsert_company(company)

    membership = Membership(
        uid=creator_uid,
        company_id=company_id,
        role="company_admin",
        departments=body.departments,
    ).model_dump()
    store.put_doc(company_id, "memberships", creator_uid, membership)

    for domain, label, primary in ALL_DOMAINS:
        configured = domain in body.departments
        dept = DepartmentConfig(
            department_id=f"dept-{domain}",
            company_id=company_id,
            domain=domain,
            name=label,
            is_primary_demo=primary,
            lead_name=body.admin_name if configured else "Unassigned",
            integration_status="connected" if configured else "not_configured",
            data_coverage_pct=85.0 if configured else 0.0,
        ).model_dump()
        store.put_doc(company_id, "departments", dept["department_id"], dept)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=creator_uid,
        actor_role="company_admin",
        action="COMPANY_WORKSPACE_CREATED",
        resource_type="company",
        resource_id=company_id,
        details={"name": body.name, "departments": body.departments},
    )
    return {"company": company}


@router.post("/companies/seed-nexus")
def seed_nexus() -> dict[str, Any]:
    summary = seed_nexus_technologies(store)
    return {"status": "seeded", **summary, "company": store.get_company(NEXUS_COMPANY_ID)}


@router.get("/companies/{company_id}/overview")
def get_company_overview(
    company_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    actor_uid, actor_role = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    company = store.get_company(company_id)
    departments = store.list_collection(company_id, "departments")
    metrics = capture_metrics_snapshot(store, company_id)
    incidents = store.list_collection(company_id, "incidents")
    sim = store.get_doc(company_id, "simulation_runs", "sim-active")
    approvals = store.list_collection(company_id, "approvals")
    verifications = store.list_collection(company_id, "verification_results")
    return {
        "actor_uid": actor_uid,
        "actor_role": actor_role,
        "company": company,
        "departments": departments,
        "metrics": metrics,
        "open_incidents": len([i for i in incidents if i.get("status") != "resolved"]),
        "incidents": incidents,
        "simulation": sim,
        "approvals": approvals,
        "verifications": verifications,
    }


@router.get("/companies/{company_id}/entities/{collection}")
def list_entities(
    company_id: str,
    collection: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    if collection not in TENANT_COLLECTIONS:
        raise HTTPException(status_code=400, detail=f"Unknown collection: {collection}")
    return {"collection": collection, "items": store.list_collection(company_id, collection)}


@router.put("/companies/{company_id}/departments/{dept_id}")
def update_department(
    company_id: str,
    dept_id: str,
    body: DepartmentUpdateRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    _, role = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    if role not in ("company_admin", "operations_director"):
        raise HTTPException(status_code=403, detail="Only admins or operations directors can configure departments.")
    dept = store.get_doc(company_id, "departments", dept_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")
    if body.lead_name is not None:
        dept["lead_name"] = body.lead_name
    if body.integration_status is not None:
        dept["integration_status"] = body.integration_status
    if body.data_coverage_pct is not None:
        dept["data_coverage_pct"] = body.data_coverage_pct
    dept["updated_at"] = utc_now_iso()
    store.put_doc(company_id, "departments", dept_id, dept)
    store.append_audit_log(
        company_id, x_actor_uid, role, "DEPARTMENT_UPDATED", "department", dept_id
    )
    return {"department": dept}


@router.post("/companies/{company_id}/ingestion/preview")
def ingestion_preview(
    company_id: str,
    body: IngestionPreviewRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    try:
        raw_bytes = base64.b64decode(body.content_base64)
        return preview_ingestion(
            store=store,
            company_id=company_id,
            file_name=body.file_name,
            raw_bytes=raw_bytes,
            target_collection=body.target_collection,
            field_mapping=body.field_mapping,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/ingestion/commit")
def ingestion_commit(
    company_id: str,
    body: IngestionCommitRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, role = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    if role == "viewer":
        raise HTTPException(status_code=403, detail="Viewers cannot commit data ingestion.")
    job = commit_ingestion(
        store=store,
        company_id=company_id,
        actor_uid=uid,
        file_name=body.file_name,
        file_format=body.file_format,
        target_collection=body.target_collection,
        records=body.records,
        total_rows=body.total_rows,
        duplicate_rows=body.duplicate_rows,
        errors=body.errors,
    )
    return {"job": job}


@router.post("/companies/{company_id}/ingestion/live-event")
def ingest_live_event(
    company_id: str,
    body: LiveEventRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    inc_id = f"inc-live-{uuid4().hex[:8]}"
    inc = {
        "incident_id": inc_id,
        "company_id": company_id,
        "title": f"[LIVE EVENT] {body.event_type}",
        "category": "operational",
        "severity": body.severity,
        "affected_entity_ids": [body.entity_id],
        "affected_departments": [body.department],
        "independent_condition": False,
        "description": body.description,
        "status": "open",
        "detected_at": utc_now_iso(),
        "provenance": ProvenanceMeta(source_system="live-event-stream").model_dump(),
    }
    store.put_doc(company_id, "incidents", inc_id, inc)
    store.append_audit_log(
        company_id, uid, "system", "LIVE_EVENT_INGESTED", "incident", inc_id
    )
    return {"incident": inc}


@router.get("/companies/{company_id}/dependencies/graph")
def dependency_graph(
    company_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    return get_graph_payload(store, company_id)


@router.get("/companies/{company_id}/dependencies/traverse/{entity_id}")
def dependency_traverse(
    company_id: str,
    entity_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    return traverse_downstream(store, company_id, entity_id)


@router.post("/companies/{company_id}/simulation/crisis")
def trigger_crisis(
    company_id: str,
    body: CrisisInjectionRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, role = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    if role not in ("company_admin", "operations_director"):
        raise HTTPException(status_code=403, detail="Only admins or operations directors can inject crisis simulations.")
    return inject_crisis(
        store=store,
        company_id=company_id,
        actor_uid=uid,
        trigger_power_disruption=body.trigger_power_disruption,
        trigger_gpu_delay=body.trigger_gpu_delay,
        trigger_security_misconfig=body.trigger_security_misconfig,
        severity=body.severity,
    )


@router.post("/companies/{company_id}/simulation/control")
def sim_control(
    company_id: str,
    body: SimulationControlRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, role = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    if role not in ("company_admin", "operations_director"):
        raise HTTPException(status_code=403, detail="Insufficient permissions to control simulation.")
    try:
        return control_simulation(store, company_id, uid, body.command)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/intelligence/investigate")
def investigate(
    company_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    try:
        return run_investigation_and_impact(store, company_id, uid)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/recovery/plan")
def plan_recovery(
    company_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    return generate_recovery_plan(store, company_id, uid)


@router.post("/companies/{company_id}/approvals")
def create_approval(
    company_id: str,
    body: SubmitApprovalRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    try:
        return {
            "approval": submit_for_approval(
                store, company_id, body.plan_id, body.strategy_id, uid, body.risk_tier
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/approvals/{approval_id}/decide")
def approval_decide(
    company_id: str,
    approval_id: str,
    body: DecideApprovalRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    uid, role = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    try:
        return {
            "approval": decide_approval(
                store, company_id, approval_id, uid, role, body.decision, body.rationale
            )
        }
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/execution/run")
def run_execution(
    company_id: str,
    body: ExecutePlanRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    uid, role = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    try:
        return execute_approved_plan(
            store, company_id, body.approval_id, uid, role, body.idempotency_key
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/verification/verify")
def verify_recovery(
    company_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    return {"verification": verify_simulation_recovery(store, company_id, uid)}


class ProvisionMembershipRequest(BaseModel):
    uid: str = Field(min_length=3, max_length=128)
    role: str = Field(default="operations_director")


@router.post("/companies/{company_id}/memberships/provision")
def provision_membership(
    company_id: str,
    body: ProvisionMembershipRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    uid, role = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    if role != "company_admin":
        raise HTTPException(
            status_code=403,
            detail="Only an authorized company_admin can provision memberships.",
        )
    try:
        saved = provision_sample_operator(
            store, uid=body.uid, role=body.role, actor_uid=uid  # type: ignore[arg-type]
        )
        return {"membership": saved}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/companies/{company_id}/audit-logs")
def get_audit_logs(
    company_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    logs = store.list_collection(company_id, "audit_logs")
    logs.sort(key=lambda item: item.get("timestamp", ""), reverse=True)
    return {"audit_logs": logs}


@router.get("/companies/{company_id}/monitoring/state")
def monitoring_state(
    company_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    return {"monitoring": get_monitoring_state(store, company_id)}


@router.post("/companies/{company_id}/monitoring/control")
def monitoring_control(
    company_id: str,
    body: MonitoringControlRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(company_id, x_actor_uid, x_actor_company, x_actor_role)
    try:
        return {"monitoring": control_monitoring(store, company_id, uid, body.command)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/monitoring/tick")
def monitoring_tick(
    company_id: str,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    return process_monitoring_event(store, company_id, uid)


@router.post("/companies/{company_id}/monitoring/mode")
def monitoring_mode(
    company_id: str,
    body: MonitoringModeRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    try:
        return {
            "monitoring": configure_monitoring_mode(
                store, company_id, uid, body.mode, body.interval_seconds
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/companies/{company_id}/monitoring/ingest")
def monitoring_ingest(
    company_id: str,
    body: MonitoringIngestRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    uid, _ = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    return process_monitoring_event(
        store,
        company_id,
        uid,
        custom_event={
            "event_id": body.event_id,
            "idempotency_key": body.idempotency_key,
            "data_origin": body.data_origin,
            "department": body.department,
            "entity_id": body.entity_id,
            "event_type": body.event_type,
            "metrics": body.metrics,
            "description": body.description,
        },
    )


@router.post("/companies/{company_id}/problems")
def create_problem(
    company_id: str,
    body: CreateProblemRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    uid, role = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    if role == "viewer":
        raise HTTPException(status_code=403, detail="Viewers cannot create enterprise problems.")
    return create_user_problem(
        store=store,
        company_id=company_id,
        actor_uid=uid,
        title=body.title,
        description=body.description,
        department=body.department,
        severity=body.severity,
        entity_id=body.entity_id,
        category_override=body.category_override,
        current_metric=body.current_metric,
        expected_metric=body.expected_metric,
        source_mode=body.source_mode,
        evidence_note=body.evidence_note,
    )


class AiAuditRequest(BaseModel):
    task_type: Literal["incident_intake", "cloud_investigation", "recovery_reasoning"]
    requested_policy: str
    selected_provider: Literal["cloud_gemini", "on_device_nano", "deterministic_fallback", "unavailable"]
    sdk_inference_source: str
    model_name: str
    duration_ms: int | None = None
    fallback_reason: str | None = None


@router.post("/companies/{company_id}/ai-audit")
def record_ai_audit(
    company_id: str,
    body: AiAuditRequest,
    x_actor_uid: str = Header(default="demo-admin"),
    x_actor_company: str | None = Header(default=None),
    x_actor_role: str = Header(default="company_admin"),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    uid, role = _verify_tenant_access(
        company_id, x_actor_uid, x_actor_company, x_actor_role, authorization
    )
    entry = store.append_audit_log(
        company_id=company_id,
        actor_uid=uid,
        actor_role=role,
        action="AI_INFERENCE_ROUTED",
        resource_type="ai_router",
        resource_id=body.task_type,
        details={
            "requested_policy": body.requested_policy,
            "selected_provider": body.selected_provider,
            "sdk_inference_source": body.sdk_inference_source,
            "model_name": body.model_name,
            "duration_ms": body.duration_ms,
            "fallback_reason": body.fallback_reason,
        },
    )
    return {"audit_log": entry}
