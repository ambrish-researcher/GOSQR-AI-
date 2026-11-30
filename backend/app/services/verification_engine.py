"""Independent Post-Execution Verification Engine."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.models.domain import VerificationResult
from app.services.simulation_engine import capture_metrics_snapshot
from app.services.store import TenantStore


def verify_simulation_recovery(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
) -> dict[str, Any]:
    """Independently inspect actual simulation state and compare before-and-after metrics."""
    sim = store.get_doc(company_id, "simulation_runs", "sim-active")
    before_metrics = (
        sim.get("before_snapshot", {}) if sim else capture_metrics_snapshot(store, company_id)
    )
    after_metrics = capture_metrics_snapshot(store, company_id)

    actions = store.list_collection(company_id, "actions")
    actions_completed = [a["title"] for a in actions if a.get("status") == "executed"]
    actions_failed = [a["title"] for a in actions if a.get("status") == "failed"]

    checks = [
        {
            "check": "DC-1 Power Capacity Stabilized (>= 9.0 MW)",
            "passed": after_metrics["dc1_available_power_mw"] >= 9.0,
            "observed": f"{after_metrics['dc1_available_power_mw']} MW",
        },
        {
            "check": "Customer-Critical Workloads Unthrottled",
            "passed": after_metrics["throttled_or_paused_workloads"] == 0,
            "observed": f"{after_metrics['throttled_or_paused_workloads']} throttled",
        },
        {
            "check": "Enterprise SLAs Restored (0 at-risk)",
            "passed": after_metrics["at_risk_slas"] == 0,
            "observed": f"{after_metrics['at_risk_slas']} at-risk SLAs",
        },
        {
            "check": "SLA Financial Penalty Exposure Cleared",
            "passed": after_metrics["sla_penalty_exposure_usd"] == 0.0,
            "observed": f"${after_metrics['sla_penalty_exposure_usd']:,.2f}",
        },
        {
            "check": "Service Account Least-Privilege Restored",
            "passed": after_metrics["misconfigured_policies"] == 0,
            "observed": f"{after_metrics['misconfigured_policies']} misconfigured",
        },
        {
            "check": "Unauthorized Access Attempts Blocked",
            "passed": after_metrics["active_unauthorized_access_exposures"] == 0,
            "observed": f"{after_metrics['active_unauthorized_access_exposures']} active exposures",
        },
    ]

    # Incident-specific workload performance verification for GPU reallocation actions
    realloc_actions = [a for a in actions if a.get("action_type") == "reallocate_gpu_workloads"]
    for act in realloc_actions:
        wl_id = act.get("target_entity_id", "wl-rnd-foundation-v4")
        wl = store.get_doc(company_id, "workloads", wl_id)
        before_s = act.get("before_state") or {}
        after_s = act.get("after_state") or {}
        target_dc = act.get("parameters", {}).get("target_datacenter_id", "dc-frankfurt-2")
        cur_dc = (wl or {}).get("datacenter_id") or after_s.get("datacenter_id")
        cur_gpus = int((wl or {}).get("allocated_gpus", after_s.get("allocated_gpus", 0)))
        req_gpus = int((wl or {}).get("required_gpus", after_s.get("required_gpus", 32)))
        before_comp = float(before_s.get("workload_completion_hours", 0.0))
        after_comp = float((wl or {}).get("workload_completion_hours", after_s.get("workload_completion_hours", 99.0)))
        before_lat = float(before_s.get("queue_latency_ms", 0.0))
        after_lat = float((wl or {}).get("queue_latency_ms", after_s.get("queue_latency_ms", 999.0)))

        comp_ok = after_comp <= 5.5 and (before_comp <= 5.5 or after_comp < before_comp)
        lat_ok = after_lat <= 30.0 and (before_lat <= 30.0 or after_lat < before_lat)
        checks.append(
            {
                "check": f"Workload {wl_id} Reallocated to {target_dc} with Full GPUs",
                "passed": cur_dc == target_dc and cur_gpus >= req_gpus and (wl or {}).get("status") == "running",
                "observed": f"dc={cur_dc}, gpus={cur_gpus}/{req_gpus}, status={(wl or {}).get('status')}",
            }
        )
        checks.append(
            {
                "check": f"Workload {wl_id} Completion & Queue Latency Recovered",
                "passed": comp_ok and lat_ok,
                "observed": f"completion {before_comp or '?'}h -> {after_comp}h; queue {before_lat or '?'}ms -> {after_lat}ms",
            }
        )

    failed_checks = [c["check"] for c in checks if not c["passed"]]
    remaining_risks: list[str] = []
    if after_metrics["delayed_purchase_orders"] > 0:
        remaining_risks.append(
            "PO-2026-884 (32x H100) remains in supplier delay; DC-2 failover absorbs load until delivery."
        )

    overall_status = (
        "execution_failed"
        if actions_failed
        else (
            "verified_recovered"
            if not failed_checks
            else ("partially_recovered" if len(failed_checks) < len(checks) else "unresolved")
        )
    )

    verification_id = f"ver-{uuid4().hex[:8]}"
    action_ids = [str(a["action_id"]) for a in actions if a.get("action_id")]
    incident_ids_set: list[str] = []
    for a in actions:
        for iid in a.get("incident_ids") or a.get("evidence_supporting") or []:
            if iid not in incident_ids_set:
                incident_ids_set.append(str(iid))
    for inc in store.list_collection(company_id, "incidents"):
        iid = inc.get("incident_id")
        if iid and iid not in incident_ids_set:
            incident_ids_set.append(str(iid))

    result = VerificationResult(
        verification_id=verification_id,
        company_id=company_id,
        run_id=sim["run_id"] if sim else "sim-active",
        overall_status=overall_status,
        before_metrics=before_metrics,
        after_metrics=after_metrics,
        actions_completed=actions_completed,
        actions_failed=actions_failed,
        action_ids=action_ids,
        incident_ids=incident_ids_set,
        remaining_risks=remaining_risks,
        unresolved_issues=failed_checks,
        checks=checks,
    ).model_dump()
    store.put_doc(company_id, "verification_results", verification_id, result)

    for act in actions:
        act["verification_result"] = overall_status
        act["verification_id"] = verification_id
        store.put_doc(company_id, "actions", act["action_id"], act)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=actor_uid,
        actor_role="system",
        action="VERIFICATION_COMPLETED",
        resource_type="verification_result",
        resource_id=verification_id,
        details={"overall_status": overall_status, "passed_checks": len(checks) - len(failed_checks)},
    )
    return result
