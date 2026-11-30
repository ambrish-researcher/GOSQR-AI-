"""Enterprise Intelligence, Impact Assessment & Recovery Decision Engine."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.models.domain import (
    DecisionReport,
    DepartmentDomain,
    ImpactAssessment,
    ImpactItem,
    RecoveryPlan,
    RecoveryStrategy,
    SimulationActionSpec,
    utc_now_iso,
)
from app.services.dependency_engine import traverse_downstream
from app.services.store import TenantStore


def run_investigation_and_impact(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
) -> dict[str, Any]:
    """Execute the 11-step investigation workflow using stored company data & dependency graph."""
    incidents = store.list_collection(company_id, "incidents")
    if not incidents:
        raise ValueError("No active incidents found. Inject a crisis or ingest an incident first.")

    dcs = store.list_collection(company_id, "datacenters")
    gpus = store.list_collection(company_id, "gpu_inventory")
    workloads = store.list_collection(company_id, "workloads")
    pos = store.list_collection(company_id, "purchase_orders")
    slas = store.list_collection(company_id, "service_commitments")
    policies = store.list_collection(company_id, "security_policies")
    access_events = store.list_collection(company_id, "access_events")

    affected_resources: set[str] = set()
    affected_departments: set[DepartmentDomain] = set()
    downstream_consequences: list[str] = []
    evidence: list[dict[str, Any]] = []
    root_causes: list[dict[str, Any]] = []
    missing_gaps: list[str] = []

    for inc in incidents:
        for eid in inc.get("affected_entity_ids", []):
            affected_resources.add(eid)
            traversal = traverse_downstream(store, company_id, eid)
            if traversal["found"]:
                for d in traversal["affected_departments"]:
                    affected_departments.add(d)
                for p in traversal["paths"][:6]:
                    downstream_consequences.append(p["explanation"])
        for dept in inc.get("affected_departments", []):
            affected_departments.add(dept)

    dc1 = next((d for d in dcs if d["datacenter_id"] == "dc-austin-1"), dcs[0] if dcs else None)
    gpu1 = next((g for g in gpus if g["gpu_id"] == "gpu-pool-dc1-h100"), gpus[0] if gpus else None)
    delayed_pos = [p for p in pos if int(p.get("delay_days", 0)) > 0]
    misconfig_policies = [p for p in policies if p.get("misconfigured")]
    unauth_events = [a for a in access_events if not a.get("authorized", True) and not a.get("blocked", False)]

    if dc1 and float(dc1["available_power_mw"]) < float(dc1["total_power_mw"]):
        deficit_mw = round(float(dc1["total_power_mw"]) - float(dc1["available_power_mw"]), 2)
        root_causes.append(
            {
                "category": "power_disruption",
                "cause": f"Austin Core DC-1 power capacity dropped by {deficit_mw} MW (from {dc1['total_power_mw']} MW to {dc1['available_power_mw']} MW).",
                "epistemic_status": "verified_fact",
                "evidence_ref": dc1["datacenter_id"],
            }
        )
        evidence.append(
            {
                "source": "datacenters/dc-austin-1",
                "fact": f"Available power = {dc1['available_power_mw']} MW (Total {dc1['total_power_mw']} MW), status={dc1['status']}",
                "observed_at": utc_now_iso(),
            }
        )

    if delayed_pos:
        for po in delayed_pos:
            root_causes.append(
                {
                    "category": "gpu_supply_delay",
                    "cause": f"Purchase order {po['po_id']} ({po['item_description']}) delayed by {po['delay_days']} days.",
                    "epistemic_status": "verified_fact",
                    "evidence_ref": po["po_id"],
                }
            )
            evidence.append(
                {
                    "source": f"purchase_orders/{po['po_id']}",
                    "fact": f"Quantity={po['quantity']} units, delay_days={po['delay_days']}, status={po['status']}",
                    "observed_at": utc_now_iso(),
                }
            )

    if misconfig_policies:
        for pol in misconfig_policies:
            root_causes.append(
                {
                    "category": "security_exposure",
                    "cause": (
                        f"Independent security misconfiguration on {pol['principal_name']}: "
                        f"excessive scopes {', '.join(pol['allowed_scopes'])}. Not caused by power loss."
                    ),
                    "epistemic_status": "verified_fact",
                    "evidence_ref": pol["policy_id"],
                }
            )
            evidence.append(
                {
                    "source": f"security_policies/{pol['policy_id']}",
                    "fact": f"least_privilege_compliant={pol['least_privilege_compliant']}, scopes={pol['allowed_scopes']}",
                    "observed_at": utc_now_iso(),
                }
            )

    if unauth_events:
        evidence.append(
            {
                "source": f"access_events/{unauth_events[0]['event_id']}",
                "fact": f"Unauthorized access attempt by {unauth_events[0]['principal_name']} on {unauth_events[0]['target_resource']}",
                "observed_at": unauth_events[0]["timestamp"],
            }
        )

    if not dc1:
        missing_gaps.append("Primary datacenter telemetry missing.")

    # Include any user-created, auto-detected, or imported-data incidents not already covered above
    covered_categories = {rc["category"] for rc in root_causes}
    for inc in incidents:
        if inc.get("status") == "resolved":
            continue
        if inc.get("category") not in covered_categories or inc.get("origin") in (
            "user_created",
            "auto_detected",
            "imported_data",
        ):
            root_causes.append(
                {
                    "category": inc.get("category", "operational"),
                    "cause": f"{inc['title']}: {inc['description']}",
                    "epistemic_status": "verified_fact"
                    if inc.get("origin") in ("auto_detected", "imported_data")
                    else "hypothesis",
                    "evidence_ref": inc["incident_id"],
                }
            )
            evidence.append(
                {
                    "source": f"incidents/{inc['incident_id']}",
                    "fact": f"Origin={inc.get('origin', 'simulated')}, severity={inc['severity']}, depts={inc.get('affected_departments', [])}",
                    "observed_at": inc.get("detected_at", utc_now_iso()),
                }
            )

    # Deterministic Impact Calculation (separated strictly from hypothetical scenarios)
    calculated_impacts: list[ImpactItem] = []
    hypothetical_scenarios: list[ImpactItem] = []

    offline_gpus = sum(int(g.get("offline_due_to_power", 0)) for g in gpus)
    if offline_gpus > 0 and gpu1:
        calculated_impacts.append(
            ImpactItem(
                kind="calculated",
                domain="infrastructure",
                metric_name="Offline H100 GPU Capacity",
                formula_id="INFRA_POWER_GPU_DERATING_V1",
                value=float(offline_gpus),
                unit="GPUs",
                evidence_refs=[gpu1["gpu_id"], dc1["datacenter_id"] if dc1 else "dc-austin-1"],
            )
        )

    throttled_wls = [w for w in workloads if w.get("status") == "throttled"]
    gpu_deficit = sum(max(0, int(w["required_gpus"]) - int(w["allocated_gpus"])) for w in throttled_wls)
    if gpu_deficit > 0:
        calculated_impacts.append(
            ImpactItem(
                kind="calculated",
                domain="research_development",
                metric_name="Active Workload GPU Deficit",
                formula_id="WORKLOAD_GPU_GAP_V1",
                value=float(gpu_deficit),
                unit="GPUs",
                evidence_refs=[w["workload_id"] for w in throttled_wls],
            )
        )

    at_risk_slas = [s for s in slas if s.get("status") in ("at_risk", "breached")]
    hourly_penalty = sum(float(s.get("penalty_per_hour_usd", 0.0)) for s in at_risk_slas)
    calculated_8h_exposure = round(hourly_penalty * 8.0, 2)
    if calculated_8h_exposure > 0:
        calculated_impacts.append(
            ImpactItem(
                kind="calculated",
                domain="finance",
                metric_name="8-Hour SLA Penalty Exposure",
                formula_id="FIN_SLA_PENALTY_8H_V1",
                value=calculated_8h_exposure,
                unit="USD",
                evidence_refs=[s["sla_id"] for s in at_risk_slas],
            )
        )
        calculated_impacts.append(
            ImpactItem(
                kind="calculated",
                domain="customer_operations",
                metric_name="At-Risk Enterprise SLAs",
                formula_id="CUST_SLA_COUNT_V1",
                value=float(len(at_risk_slas)),
                unit="contracts",
                evidence_refs=[s["sla_id"] for s in at_risk_slas],
            )
        )

    delayed_value = sum(float(p.get("total_cost_usd", 0.0)) for p in delayed_pos)
    if delayed_value > 0:
        calculated_impacts.append(
            ImpactItem(
                kind="calculated",
                domain="procurement",
                metric_name="Delayed GPU CapEx Capital Tied Up",
                formula_id="PROC_DELAYED_PO_USD_V1",
                value=delayed_value,
                unit="USD",
                evidence_refs=[p["po_id"] for p in delayed_pos],
            )
        )

    if misconfig_policies:
        calculated_impacts.append(
            ImpactItem(
                kind="calculated",
                domain="security_compliance",
                metric_name="Non-Compliant Over-Permissive Service Accounts",
                formula_id="SEC_POLICY_VIOLATION_COUNT_V1",
                value=float(len(misconfig_policies)),
                unit="accounts",
                evidence_refs=[p["policy_id"] for p in misconfig_policies],
            )
        )

    # Hypothetical 24h unmitigated scenario (explicitly labelled hypothetical)
    hypothetical_scenarios.append(
        ImpactItem(
            kind="hypothetical",
            domain="finance",
            metric_name="Projected 24h Unmitigated Outage & Churn Exposure",
            formula_id="HYPOTHETICAL_24H_ESCALATION_V1",
            value=round(calculated_8h_exposure * 3.0 + (45000.0 if misconfig_policies else 0.0), 2),
            unit="USD",
            assumptions=[
                "Assumes no GPU workload reallocation or DC-2 failover within 24 hours.",
                "Includes estimated regulatory review cost if over-permissive account remains active.",
            ],
        )
    )

    assessment_id = f"imp-{uuid4().hex[:8]}"
    assessment = ImpactAssessment(
        assessment_id=assessment_id,
        company_id=company_id,
        incident_ids=[i["incident_id"] for i in incidents],
        calculated_impacts=calculated_impacts,
        hypothetical_scenarios=hypothetical_scenarios,
        total_estimated_exposure_usd=calculated_8h_exposure,
        affected_departments=sorted(affected_departments),
        missing_data_gaps=missing_gaps,
    ).model_dump()
    store.put_doc(company_id, "impact_assessments", assessment_id, assessment)

    decision_id = f"dec-{uuid4().hex[:8]}"
    report = DecisionReport(
        decision_id=decision_id,
        company_id=company_id,
        incident_summary=(
            f"Detected {len(incidents)} active crisis condition(s) impacting "
            f"{len(affected_departments)} departments with ${calculated_8h_exposure:,.0f} calculated 8h SLA exposure."
        ),
        root_causes=root_causes,
        affected_departments=sorted(affected_departments),
        affected_resources=sorted(affected_resources),
        downstream_consequences=list(dict.fromkeys(downstream_consequences))[:12],
        evidence=evidence,
        confidence_score=0.92 if not missing_gaps else 0.71,
        uncertainty_notes=[
            "Supplier Apex Silicon revised air-freight ETA is pending carrier confirmation.",
            "Security misconfiguration is confirmed independent of DC-1 power disruption.",
        ],
        recommended_next_steps=[
            "Generate multi-strategy recovery options balancing DC-2 GPU failover and security lockdown.",
            "Route recommended recovery plan to human approver before executing simulator mutations.",
        ],
    ).model_dump()
    store.put_doc(company_id, "decisions", decision_id, report)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=actor_uid,
        actor_role="analyst",
        action="INVESTIGATION_COMPLETED",
        resource_type="decision",
        resource_id=decision_id,
        details={"incidents": len(incidents), "calculated_exposure_usd": calculated_8h_exposure},
    )

    return {"investigation": report, "impact_assessment": assessment}


def generate_recovery_plan(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
) -> dict[str, Any]:
    """Deterministically evaluate and compare 3 context-specific recovery strategies."""
    plan_id = f"plan-{uuid4().hex[:8]}"
    incidents = [i for i in store.list_collection(company_id, "incidents") if i.get("status") != "resolved"]
    categories = {i.get("category", "operational") for i in incidents}

    # For unfamiliar/single-domain incidents (not the 3-condition power+security crisis), generate context-specific strategies
    is_flagship_combo = "power_disruption" in categories and "security_exposure" in categories
    if incidents and not is_flagship_combo:
        strategies: list[RecoveryStrategy] = []
        if "gpu_supply_delay" in categories:
            s1_actions = [
                SimulationActionSpec(
                    action_id=f"act-{uuid4().hex[:8]}",
                    company_id=company_id,
                    plan_id=plan_id,
                    action_type="expedite_gpu_po",
                    title="Expedite Apex Silicon PO-2026-884 via priority air freight",
                    target_system="Procurement ERP Connector (Simulator)",
                    target_entity_id="po-gpu-2026-884",
                    expected_outcome="Cut 32x H100 delivery delay to <= 2 days.",
                    verification_condition="po-gpu-2026-884.status == 'expedited'",
                    estimated_cost_usd=18500.0,
                ),
                SimulationActionSpec(
                    action_id=f"act-{uuid4().hex[:8]}",
                    company_id=company_id,
                    plan_id=plan_id,
                    action_type="reschedule_non_critical_jobs",
                    title="Reschedule non-critical Vision Ablation Sweep to free 24 H100 GPUs",
                    target_system="GPU Workload Scheduler (Simulator)",
                    target_entity_id="wl-rnd-experimental-ablation",
                    expected_outcome="Bridge compute gap in DC-2 while expedited GPUs arrive.",
                    verification_condition="wl-rnd-experimental-ablation.status == 'rescheduled'",
                    estimated_cost_usd=1500.0,
                ),
                SimulationActionSpec(
                    action_id=f"act-{uuid4().hex[:8]}",
                    company_id=company_id,
                    plan_id=plan_id,
                    action_type="reallocate_gpu_workloads",
                    title="Reallocate Nexus-Core v4 training to reclaimed DC-2 H100 pool",
                    target_system="Multi-Region Compute Router (Simulator)",
                    target_entity_id="wl-rnd-foundation-v4",
                    expected_outcome="Protect customer-linked training deadline.",
                    verification_condition="wl-rnd-foundation-v4.status == 'running'",
                    estimated_cost_usd=4200.0,
                ),
            ]
            strategies = [
                RecoveryStrategy(
                    strategy_id="strat-supply-expedite-rebalance",
                    name="Strategy A: Priority PO Expedite + DC-2 Compute Rebalance",
                    summary="Expedite PO-2026-884 and preempt non-critical ablation jobs to protect R&D and customer commitments.",
                    business_continuity_score=94.0,
                    infrastructure_capacity_score=90.0,
                    gpu_availability_score=92.0,
                    financial_cost_usd=24200.0,
                    customer_commitment_score=96.0,
                    workload_priority_score=95.0,
                    security_risk_reduction_score=100.0,
                    operational_feasibility_score=93.0,
                    recovery_time_minutes=25,
                    composite_score=93.8,
                    trade_offs=["Adds $18.5k expedite fee; delays non-critical ablation sweep."],
                    risks=["Carrier customs slot remains subject to transit confirmation."],
                    actions=s1_actions,
                ),
                RecoveryStrategy(
                    strategy_id="strat-supply-rebalance-only",
                    name="Strategy B: Internal DC-2 GPU Reallocation Only (Zero CapEx)",
                    summary="Rebalance existing DC-2 capacity without paying expedite surcharges.",
                    business_continuity_score=84.0,
                    infrastructure_capacity_score=82.0,
                    gpu_availability_score=78.0,
                    financial_cost_usd=5700.0,
                    customer_commitment_score=88.0,
                    workload_priority_score=85.0,
                    security_risk_reduction_score=100.0,
                    operational_feasibility_score=96.0,
                    recovery_time_minutes=15,
                    composite_score=84.5,
                    trade_offs=["Saves $18.5k but leaves zero buffer if demand spikes before PO arrives."],
                    risks=["Extended delay beyond 14 days could impact Q4 training milestones."],
                    actions=s1_actions[1:],
                ),
                RecoveryStrategy(
                    strategy_id="strat-supply-defer",
                    name="Strategy C: Absorb Delay & Defer Training Milestones",
                    summary="Hold current schedule and notify customers of training delay.",
                    business_continuity_score=65.0,
                    infrastructure_capacity_score=80.0,
                    gpu_availability_score=62.0,
                    financial_cost_usd=0.0,
                    customer_commitment_score=60.0,
                    workload_priority_score=64.0,
                    security_risk_reduction_score=100.0,
                    operational_feasibility_score=98.0,
                    recovery_time_minutes=5,
                    composite_score=68.0,
                    trade_offs=["Zero direct spend, but risks Meridian expansion contract SLA."],
                    risks=["High customer churn / SLA penalty risk."],
                    actions=[s1_actions[1]],
                ),
            ]
        else:
            # Generic contextual recovery for security, power, or operational user-created/auto-discovered incidents
            ev_ids = [i["incident_id"] for i in incidents]
            base_actions = [
                SimulationActionSpec(
                    action_id=f"act-{uuid4().hex[:8]}",
                    company_id=company_id,
                    plan_id=plan_id,
                    action_type="prioritize_customer_workloads",
                    title="Protect customer-critical workloads & verify SLA compliance",
                    target_system="Customer SLA Orchestrator (Simulator)",
                    target_entity_id="wl-meridian-fraud-inf",
                    evidence_supporting=ev_ids,
                    risk="Low — reserves existing H100 slots for customer inference",
                    expected_completion_minutes=8,
                    expected_outcome="Ensure customer-facing SLAs remain met during mitigation.",
                    verification_condition="at_risk_slas == 0",
                    estimated_cost_usd=2500.0,
                ),
                SimulationActionSpec(
                    action_id=f"act-{uuid4().hex[:8]}",
                    company_id=company_id,
                    plan_id=plan_id,
                    action_type="reschedule_non_critical_jobs",
                    title="Reclaim 24 H100 GPUs on DC-2 from non-critical ablation jobs",
                    target_system="GPU Workload Scheduler (Simulator)",
                    target_entity_id="wl-rnd-experimental-ablation",
                    evidence_supporting=ev_ids,
                    risk="Low — defers experimental non-SLA job",
                    expected_completion_minutes=5,
                    expected_outcome="Ensure DC-2 has >= 32 free H100 GPUs before workload reallocation.",
                    verification_condition="wl-rnd-experimental-ablation.status == 'rescheduled'",
                    estimated_cost_usd=1200.0,
                ),
                SimulationActionSpec(
                    action_id=f"act-{uuid4().hex[:8]}",
                    company_id=company_id,
                    plan_id=plan_id,
                    action_type="reallocate_gpu_workloads",
                    title="Rebalance compute workloads to healthy DC-2 pool to relieve latency/queue drift",
                    target_system="Multi-Region Compute Router (Simulator)",
                    target_entity_id="wl-rnd-foundation-v4",
                    parameters={"target_datacenter_id": "dc-frankfurt-2"},
                    evidence_supporting=ev_ids,
                    risk="Low — uses idle DC-2 capacity",
                    expected_completion_minutes=12,
                    expected_outcome="Relieve queue latency and restore workload completion rate.",
                    verification_condition="wl-rnd-foundation-v4.status == 'running'",
                    estimated_cost_usd=4200.0,
                ),
                SimulationActionSpec(
                    action_id=f"act-{uuid4().hex[:8]}",
                    company_id=company_id,
                    plan_id=plan_id,
                    action_type="restrict_service_account",
                    title="Enforce least-privilege IAM policy check across migration accounts",
                    target_system="IAM Policy Engine (Simulator)",
                    target_entity_id="pol-migration-svc",
                    evidence_supporting=ev_ids,
                    risk="Minimal — tightens permissions without disrupting inference",
                    expected_completion_minutes=3,
                    expected_outcome="Verify zero overly permissive service accounts.",
                    verification_condition="misconfigured_policies == 0",
                    estimated_cost_usd=0.0,
                ),
            ]
            if "power_disruption" in categories:
                base_actions.append(
                    SimulationActionSpec(
                        action_id=f"act-{uuid4().hex[:8]}",
                        company_id=company_id,
                        plan_id=plan_id,
                        action_type="adjust_power_allocation",
                        title="Activate DC-1 auxiliary power tie (+3.6 MW)",
                        target_system="DCIM Power Controller (Simulator)",
                        target_entity_id="dc-austin-1",
                        expected_outcome="Restore DC-1 power headroom above 9.0 MW.",
                        verification_condition="dc1.available_power_mw >= 9.0",
                        estimated_cost_usd=9500.0,
                    )
                )
            strategies = [
                RecoveryStrategy(
                    strategy_id="strat-contextual-mitigation",
                    name="Strategy A: Targeted Containment & SLA Protection",
                    summary=f"Targeted mitigation for active {', '.join(sorted(categories))} incident(s) using validated backend handlers.",
                    business_continuity_score=93.0,
                    infrastructure_capacity_score=91.0,
                    gpu_availability_score=90.0,
                    financial_cost_usd=sum(a.estimated_cost_usd for a in base_actions),
                    customer_commitment_score=96.0,
                    workload_priority_score=94.0,
                    security_risk_reduction_score=98.0,
                    operational_feasibility_score=95.0,
                    recovery_time_minutes=15,
                    composite_score=93.4,
                    trade_offs=["Applies controlled containment and SLA protection immediately."],
                    risks=["Requires authorized human approval before simulator execution."],
                    actions=base_actions,
                ),
                RecoveryStrategy(
                    strategy_id="strat-conservative-freeze",
                    name="Strategy B: Conservative Workload Freeze & Audit",
                    summary="Prioritize customer inference and freeze non-critical changes pending review.",
                    business_continuity_score=82.0,
                    infrastructure_capacity_score=85.0,
                    gpu_availability_score=80.0,
                    financial_cost_usd=2500.0,
                    customer_commitment_score=90.0,
                    workload_priority_score=78.0,
                    security_risk_reduction_score=95.0,
                    operational_feasibility_score=97.0,
                    recovery_time_minutes=10,
                    composite_score=83.6,
                    trade_offs=["Slower root-cause remediation; pauses non-critical initiatives."],
                    risks=["May delay internal R&D schedules."],
                    actions=[base_actions[0]],
                ),
            ]

        plan = RecoveryPlan(
            plan_id=plan_id,
            company_id=company_id,
            recommended_strategy_id=strategies[0].strategy_id,
            strategies=strategies,
        ).model_dump()
        store.put_doc(company_id, "recovery_plans", plan_id, plan)
        store.append_audit_log(
            company_id, actor_uid, "analyst", "RECOVERY_PLAN_GENERATED", "recovery_plan", plan_id,
            {"mode": "contextual_dynamic", "categories": sorted(categories)},
        )
        return plan

    # Strategy A (Recommended): Balanced DC-2 Failover + Priority Preemption + Zero-Trust Lockdown
    strat_a_actions = [
        SimulationActionSpec(
            action_id=f"act-{uuid4().hex[:8]}",
            company_id=company_id,
            plan_id=plan_id,
            action_type="restrict_service_account",
            title="Restrict svc-workload-migrator to least-privilege compute scopes",
            target_system="IAM Policy Engine (Simulator)",
            target_entity_id="pol-migration-svc",
            parameters={"allowed_scopes": ["compute.workloads.read"]},
            expected_outcome="Eliminate finance/customer PII scope exposure immediately.",
            verification_condition="least_privilege_compliant == True and misconfigured == False",
            estimated_cost_usd=0.0,
        ),
        SimulationActionSpec(
            action_id=f"act-{uuid4().hex[:8]}",
            company_id=company_id,
            plan_id=plan_id,
            action_type="revoke_excessive_permissions",
            title="Block & revoke unauthorized access session on finance_records",
            target_system="Zero-Trust Access Gateway (Simulator)",
            target_entity_id="access_events",
            expected_outcome="All unauthorized access attempts marked blocked=True.",
            verification_condition="active_unauthorized_access_exposures == 0",
            depends_on=[],
            estimated_cost_usd=0.0,
        ),
        SimulationActionSpec(
            action_id=f"act-{uuid4().hex[:8]}",
            company_id=company_id,
            plan_id=plan_id,
            action_type="reschedule_non_critical_jobs",
            title="Reschedule non-critical Vision Ablation Sweep (frees 24 H100 GPUs in DC-2)",
            target_system="GPU Workload Scheduler (Simulator)",
            target_entity_id="wl-rnd-experimental-ablation",
            parameters={"new_status": "rescheduled"},
            expected_outcome="Reclaim 24 H100 GPUs in Frankfurt DC-2 for high-priority failover.",
            verification_condition="wl-rnd-experimental-ablation.status == 'rescheduled'",
            estimated_cost_usd=1500.0,
        ),
        SimulationActionSpec(
            action_id=f"act-{uuid4().hex[:8]}",
            company_id=company_id,
            plan_id=plan_id,
            action_type="prioritize_customer_workloads",
            title="Prioritize Meridian Fraud & Helix Clinical Inference on DC-1 + DC-2",
            target_system="Customer SLA Orchestrator (Simulator)",
            target_entity_id="wl-meridian-fraud-inf",
            expected_outcome="Restore 100% required GPUs for customer-critical inference and clear SLA risk.",
            verification_condition="at_risk_slas == 0",
            estimated_cost_usd=4200.0,
        ),
        SimulationActionSpec(
            action_id=f"act-{uuid4().hex[:8]}",
            company_id=company_id,
            plan_id=plan_id,
            action_type="reallocate_gpu_workloads",
            title="Fail over Nexus-Core v4 training batch to reclaimed DC-2 H100 capacity",
            target_system="Multi-Region Compute Router (Simulator)",
            target_entity_id="wl-rnd-foundation-v4",
            parameters={"target_datacenter_id": "dc-frankfurt-2"},
            expected_outcome="Keep R&D training running on DC-2 while DC-1 substation repairs complete.",
            verification_condition="wl-rnd-foundation-v4.status == 'running'",
            estimated_cost_usd=6800.0,
        ),
        SimulationActionSpec(
            action_id=f"act-{uuid4().hex[:8]}",
            company_id=company_id,
            plan_id=plan_id,
            action_type="adjust_power_allocation",
            title="Activate DC-1 auxiliary battery/grid tie (+3.6 MW) for critical racks",
            target_system="DCIM Power Controller (Simulator)",
            target_entity_id="dc-austin-1",
            parameters={"restore_mw": 3.6},
            expected_outcome="Stabilize DC-1 available power above critical SLA floor.",
            verification_condition="dc1.available_power_mw >= 9.0",
            estimated_cost_usd=9500.0,
        ),
    ]

    strat_a = RecoveryStrategy(
        strategy_id="strat-balanced-failover",
        name="Strategy A: Cross-Region GPU Failover + Priority Preemption + IAM Lockdown",
        summary=(
            "Preempt non-critical DC-2 ablation jobs, prioritize customer-critical inference, "
            "fail over R&D training to DC-2, engage DC-1 auxiliary power, and immediately lock down "
            "the misconfigured service account."
        ),
        business_continuity_score=95.0,
        infrastructure_capacity_score=88.0,
        gpu_availability_score=91.0,
        financial_cost_usd=22000.0,
        customer_commitment_score=97.0,
        workload_priority_score=96.0,
        security_risk_reduction_score=99.0,
        operational_feasibility_score=94.0,
        recovery_time_minutes=18,
        composite_score=94.2,
        trade_offs=[
            "Delays non-critical Vision Ablation Sweep by ~18 hours.",
            "Incurs $22,000 auxiliary power & cross-region egress cost (vs $148,000+ SLA penalty).",
        ],
        risks=["Requires operations director or company admin sign-off for DC-2 preemption."],
        actions=strat_a_actions,
    )

    strat_b = RecoveryStrategy(
        strategy_id="strat-expedite-hardware",
        name="Strategy B: Emergency Air-Freight GPU Expedite + Diesel Backup",
        summary="Pay emergency air-freight surcharge on PO-2026-884 and run DC-1 full diesel backup.",
        business_continuity_score=76.0,
        infrastructure_capacity_score=80.0,
        gpu_availability_score=68.0,
        financial_cost_usd=118000.0,
        customer_commitment_score=74.0,
        workload_priority_score=72.0,
        security_risk_reduction_score=99.0,
        operational_feasibility_score=62.0,
        recovery_time_minutes=720,
        composite_score=74.5,
        trade_offs=["High $118k cost and 12-hour hardware transit delay leaves SLAs exposed."],
        risks=["Air-freight customs clearance may still slip beyond 24h SLA window."],
        actions=[strat_a_actions[0], strat_a_actions[1]],
    )

    strat_c = RecoveryStrategy(
        strategy_id="strat-pause-all-rnd",
        name="Strategy C: Hard Freeze All R&D + Security Containment Only",
        summary="Pause all R&D training indefinitely to protect customer inference without failover.",
        business_continuity_score=72.0,
        infrastructure_capacity_score=75.0,
        gpu_availability_score=70.0,
        financial_cost_usd=4500.0,
        customer_commitment_score=85.0,
        workload_priority_score=65.0,
        security_risk_reduction_score=99.0,
        operational_feasibility_score=96.0,
        recovery_time_minutes=12,
        composite_score=78.9,
        trade_offs=["Misses Nexus-Core v4 training deadline tied to Meridian expansion contract."],
        risks=["Downstream R&D milestone penalty risk after 36 hours."],
        actions=[strat_a_actions[0], strat_a_actions[1], strat_a_actions[3]],
    )

    plan = RecoveryPlan(
        plan_id=plan_id,
        company_id=company_id,
        recommended_strategy_id=strat_a.strategy_id,
        strategies=[strat_a, strat_c, strat_b],
    ).model_dump()
    store.put_doc(company_id, "recovery_plans", plan_id, plan)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=actor_uid,
        actor_role="analyst",
        action="RECOVERY_PLAN_GENERATED",
        resource_type="recovery_plan",
        resource_id=plan_id,
        details={"recommended": strat_a.strategy_id, "strategies_evaluated": 3},
    )
    return plan
