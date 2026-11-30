"""Canonical Pydantic v2 domain models for GOSQR AI (all 29 Firestore collections)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


DepartmentDomain = Literal[
    "finance",
    "hr",
    "infrastructure",
    "procurement",
    "research_development",
    "sales",
    "customer_operations",
    "supply_chain",
    "it_operations",
    "security_compliance",
]

TenantRole = Literal[
    "viewer",
    "analyst",
    "dept_manager",
    "finance_controller",
    "operations_director",
    "company_admin",
]

SeverityLevel = Literal["low", "medium", "high", "critical"]
EpistemicStatus = Literal["verified_fact", "hypothesis", "contradicted", "missing_data"]


class ProvenanceMeta(BaseModel):
    source_system: str = "gosqr-core"
    source_ref: str = ""
    observed_at: str = Field(default_factory=utc_now_iso)
    ingested_at: str = Field(default_factory=utc_now_iso)
    synthetic: bool = False
    reliability_score: float = Field(default=0.95, ge=0.0, le=1.0)


class Company(BaseModel):
    company_id: str
    name: str
    industry: str
    size: str
    locations: list[str]
    admin_name: str
    admin_email: str
    base_currency: str = "USD"
    onboarding_completed: bool = False
    is_sample: bool = False
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class UserProfile(BaseModel):
    uid: str
    email: str
    display_name: str
    created_at: str = Field(default_factory=utc_now_iso)


class Membership(BaseModel):
    uid: str
    company_id: str
    role: TenantRole
    departments: list[DepartmentDomain] = Field(default_factory=list)
    status: Literal["active", "suspended"] = "active"
    updated_at: str = Field(default_factory=utc_now_iso)


class DepartmentConfig(BaseModel):
    department_id: str
    company_id: str
    domain: DepartmentDomain
    name: str
    is_primary_demo: bool = False
    lead_name: str = ""
    integration_status: Literal["connected", "pending", "degraded", "not_configured"] = "connected"
    allowed_roles: list[TenantRole] = Field(
        default_factory=lambda: ["viewer", "analyst", "dept_manager", "company_admin"]
    )
    data_coverage_pct: float = Field(default=100.0, ge=0.0, le=100.0)
    updated_at: str = Field(default_factory=utc_now_iso)


class DataSource(BaseModel):
    source_id: str
    company_id: str
    name: str
    source_type: Literal["file_upload", "authorized_api", "live_event"]
    department: DepartmentDomain
    status: Literal["active", "paused", "error"] = "active"
    last_sync_at: str = Field(default_factory=utc_now_iso)
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class IntegrationConfig(BaseModel):
    integration_id: str
    company_id: str
    provider: str
    department: DepartmentDomain
    auth_mode: Literal["oauth2", "api_token_vault", "webhook_hmac"] = "oauth2"
    status: Literal["connected", "disconnected", "pending_auth"] = "connected"
    endpoint_hint: str = ""
    updated_at: str = Field(default_factory=utc_now_iso)


class IngestionJob(BaseModel):
    job_id: str
    company_id: str
    file_name: str
    file_format: Literal["csv", "xlsx", "json", "api", "live_event"]
    target_collection: str
    total_rows: int = 0
    valid_rows: int = 0
    duplicate_rows: int = 0
    error_rows: int = 0
    errors: list[str] = Field(default_factory=list)
    status: Literal["previewed", "completed", "failed"] = "completed"
    created_at: str = Field(default_factory=utc_now_iso)


class DocumentRecord(BaseModel):
    doc_id: str
    company_id: str
    title: str
    department: DepartmentDomain
    extracted_summary: str = ""
    classification: str = "operational"
    processed_by: Literal["on_device", "cloud_gemini", "local_heuristic"] = "local_heuristic"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class FinanceRecord(BaseModel):
    record_id: str
    company_id: str
    department: DepartmentDomain = "finance"
    category: str
    monthly_budget_usd: float
    actual_spend_usd: float
    contingency_reserve_usd: float
    sla_penalty_exposure_usd: float = 0.0
    hourly_downtime_cost_usd: float = 0.0
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class InfrastructureAsset(BaseModel):
    asset_id: str
    company_id: str
    datacenter_id: str
    name: str
    asset_type: Literal["compute_cluster", "pdu", "storage_array", "network_fabric"]
    capacity_units: float
    utilized_units: float
    status: Literal["healthy", "degraded", "offline"] = "healthy"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class Datacenter(BaseModel):
    datacenter_id: str
    company_id: str
    name: str
    region: str
    total_power_mw: float
    available_power_mw: float
    used_power_mw: float
    pue: float = 1.24
    status: Literal["nominal", "power_constrained", "critical"] = "nominal"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class GpuInventory(BaseModel):
    gpu_id: str
    company_id: str
    datacenter_id: str
    model_name: str
    total_units: int
    allocated_units: int
    available_units: int
    reserved_customer_units: int
    offline_due_to_power: int = 0
    status: Literal["healthy", "constrained", "critical"] = "healthy"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class Workload(BaseModel):
    workload_id: str
    company_id: str
    department: DepartmentDomain
    name: str
    workload_type: Literal["customer_inference", "ai_training", "batch_analytics"]
    priority: Literal["critical", "high", "normal", "low"]
    required_gpus: int
    allocated_gpus: int
    datacenter_id: str
    deadline_hours: float
    progress_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    workload_completion_hours: float = 4.2
    queue_latency_ms: float = 18.0
    measurement_timestamp: str = Field(default_factory=utc_now_iso)
    status: Literal["running", "throttled", "paused", "rescheduled", "completed"] = "running"
    customer_id: str | None = None
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class Supplier(BaseModel):
    supplier_id: str
    company_id: str
    name: str
    category: str
    on_time_rate_pct: float
    lead_time_days: int
    status: Literal["active", "delayed", "at_risk"] = "active"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class PurchaseOrder(BaseModel):
    po_id: str
    company_id: str
    supplier_id: str
    item_description: str
    quantity: int
    unit_cost_usd: float
    total_cost_usd: float
    expected_delivery_days: int
    delay_days: int = 0
    target_datacenter_id: str
    status: Literal["in_transit", "delayed", "delivered", "expedited"] = "in_transit"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class Customer(BaseModel):
    customer_id: str
    company_id: str
    name: str
    tier: Literal["enterprise_platinum", "enterprise_gold", "growth"]
    annual_contract_value_usd: float
    status: Literal["healthy", "at_risk", "sla_breach"] = "healthy"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class ServiceCommitment(BaseModel):
    sla_id: str
    company_id: str
    customer_id: str
    workload_id: str
    uptime_target_pct: float
    current_projected_uptime_pct: float
    max_latency_ms: float
    penalty_per_hour_usd: float
    status: Literal["met", "at_risk", "breached"] = "met"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class DependencyEdge(BaseModel):
    edge_id: str
    company_id: str
    source_id: str
    source_type: str
    source_label: str
    source_department: DepartmentDomain
    relation: str
    target_id: str
    target_type: str
    target_label: str
    target_department: DepartmentDomain
    criticality: SeverityLevel = "high"
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class SecurityPolicy(BaseModel):
    policy_id: str
    company_id: str
    principal_name: str
    principal_type: Literal["service_account", "iam_role", "api_key"]
    allowed_scopes: list[str]
    least_privilege_compliant: bool = True
    misconfigured: bool = False
    risk_level: SeverityLevel = "low"
    updated_at: str = Field(default_factory=utc_now_iso)
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class AccessEvent(BaseModel):
    event_id: str
    company_id: str
    principal_name: str
    target_resource: str
    action: str
    authorized: bool
    blocked: bool = False
    reason: str
    timestamp: str = Field(default_factory=utc_now_iso)
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class Incident(BaseModel):
    incident_id: str
    company_id: str
    title: str
    category: Literal["power_disruption", "gpu_supply_delay", "security_exposure", "operational"]
    severity: SeverityLevel
    affected_entity_ids: list[str]
    affected_departments: list[DepartmentDomain]
    independent_condition: bool = False
    description: str
    status: Literal["open", "investigating", "mitigating", "resolved"] = "open"
    detected_at: str = Field(default_factory=utc_now_iso)
    provenance: ProvenanceMeta = Field(default_factory=ProvenanceMeta)


class ImpactItem(BaseModel):
    kind: Literal["calculated", "hypothetical"]
    domain: DepartmentDomain
    metric_name: str
    formula_id: str
    value: float
    unit: str
    evidence_refs: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class ImpactAssessment(BaseModel):
    assessment_id: str
    company_id: str
    incident_ids: list[str]
    calculated_impacts: list[ImpactItem]
    hypothetical_scenarios: list[ImpactItem]
    total_estimated_exposure_usd: float
    affected_departments: list[DepartmentDomain]
    missing_data_gaps: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)


class SimulationActionSpec(BaseModel):
    action_id: str
    company_id: str
    plan_id: str
    action_type: Literal[
        "reallocate_gpu_workloads",
        "reschedule_non_critical_jobs",
        "prioritize_customer_workloads",
        "adjust_power_allocation",
        "restrict_service_account",
        "revoke_excessive_permissions",
        "expedite_gpu_po",
    ]
    title: str
    target_system: str
    target_entity_id: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    expected_outcome: str
    verification_condition: str
    evidence_supporting: list[str] = Field(default_factory=list)
    risk: str = "Low operational risk under simulator bounds"
    expected_completion_minutes: int = 10
    depends_on: list[str] = Field(default_factory=list)
    estimated_cost_usd: float = 0.0
    status: Literal["pending", "approved", "executed", "failed", "rejected"] = "pending"


class RecoveryStrategy(BaseModel):
    strategy_id: str
    name: str
    summary: str
    business_continuity_score: float
    infrastructure_capacity_score: float
    gpu_availability_score: float
    financial_cost_usd: float
    customer_commitment_score: float
    workload_priority_score: float
    security_risk_reduction_score: float
    operational_feasibility_score: float
    recovery_time_minutes: int
    composite_score: float
    trade_offs: list[str]
    risks: list[str]
    actions: list[SimulationActionSpec]


class RecoveryPlan(BaseModel):
    plan_id: str
    company_id: str
    recommended_strategy_id: str
    strategies: list[RecoveryStrategy]
    created_at: str = Field(default_factory=utc_now_iso)


class DecisionReport(BaseModel):
    decision_id: str
    company_id: str
    incident_summary: str
    root_causes: list[dict[str, Any]]
    affected_departments: list[DepartmentDomain]
    affected_resources: list[str]
    downstream_consequences: list[str]
    evidence: list[dict[str, Any]]
    confidence_score: float
    uncertainty_notes: list[str]
    recommended_next_steps: list[str]
    ai_engine_used: str = "hybrid_python_plus_gemini"
    created_at: str = Field(default_factory=utc_now_iso)


class ApprovalRecord(BaseModel):
    approval_id: str
    company_id: str
    plan_id: str
    strategy_id: str
    risk_tier: SeverityLevel
    requested_by_uid: str
    approver_uid: str | None = None
    approver_role: TenantRole | None = None
    status: Literal["pending_approval", "approved", "rejected", "changes_requested", "executed", "verified"] = (
        "pending_approval"
    )
    rationale: str = ""
    action_history: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class SimulationRun(BaseModel):
    run_id: str
    company_id: str
    status: Literal["idle", "running", "paused", "recovered"] = "idle"
    severity: SeverityLevel = "high"
    injected_conditions: list[str] = Field(default_factory=list)
    before_snapshot: dict[str, Any] = Field(default_factory=dict)
    started_at: str | None = None
    updated_at: str = Field(default_factory=utc_now_iso)


class VerificationResult(BaseModel):
    verification_id: str
    company_id: str
    run_id: str
    overall_status: Literal[
        "verified_recovered",
        "partially_recovered",
        "unresolved",
        "execution_failed",
        "verification_failed",
    ]
    before_metrics: dict[str, Any]
    after_metrics: dict[str, Any]
    actions_completed: list[str]
    actions_failed: list[str]
    action_ids: list[str] = Field(default_factory=list)
    incident_ids: list[str] = Field(default_factory=list)
    remaining_risks: list[str]
    unresolved_issues: list[str]
    checks: list[dict[str, Any]]
    verified_at: str = Field(default_factory=utc_now_iso)


class AuditLog(BaseModel):
    log_id: str
    company_id: str
    actor_uid: str
    actor_role: str
    action: str
    resource_type: str
    resource_id: str
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=utc_now_iso)
