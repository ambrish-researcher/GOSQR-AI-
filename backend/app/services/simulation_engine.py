"""Controlled Crisis Simulation Engine for Nexus Technologies."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.models.domain import (
    AccessEvent,
    Incident,
    ProvenanceMeta,
    SeverityLevel,
    SimulationRun,
    utc_now_iso,
)
from app.services.seed_nexus import NEXUS_COMPANY_ID, seed_nexus_technologies
from app.services.store import TenantStore

SEVERITY_FACTOR: dict[SeverityLevel, float] = {
    "low": 0.20,
    "medium": 0.35,
    "high": 0.50,
    "critical": 0.65,
}


def capture_metrics_snapshot(store: TenantStore, company_id: str) -> dict[str, Any]:
    dcs = store.list_collection(company_id, "datacenters")
    gpus = store.list_collection(company_id, "gpu_inventory")
    workloads = store.list_collection(company_id, "workloads")
    pos = store.list_collection(company_id, "purchase_orders")
    policies = store.list_collection(company_id, "security_policies")
    access_events = store.list_collection(company_id, "access_events")
    slas = store.list_collection(company_id, "service_commitments")
    fin = store.list_collection(company_id, "finance_records")

    dc1 = next((d for d in dcs if d["datacenter_id"] == "dc-austin-1"), dcs[0] if dcs else None)
    total_avail_gpus = sum(int(g.get("available_units", 0)) for g in gpus)
    total_offline_gpus = sum(int(g.get("offline_due_to_power", 0)) for g in gpus)
    throttled_or_paused = sum(1 for w in workloads if w.get("status") in ("throttled", "paused"))
    delayed_pos = sum(1 for p in pos if int(p.get("delay_days", 0)) > 0)
    misconfigured = sum(1 for p in policies if p.get("misconfigured"))
    unauth_attempts = sum(1 for a in access_events if not a.get("authorized", True) and not a.get("blocked", False))
    at_risk_slas = sum(1 for s in slas if s.get("status") in ("at_risk", "breached"))
    total_penalty_exposure = sum(float(f.get("sla_penalty_exposure_usd", 0.0)) for f in fin)
    completion_vals = [float(w.get("workload_completion_hours", 4.2)) for w in workloads]
    latency_vals = [float(w.get("queue_latency_ms", 18.0)) for w in workloads]

    return {
        "dc1_available_power_mw": round(float(dc1["available_power_mw"]), 2) if dc1 else 0.0,
        "dc1_total_power_mw": round(float(dc1["total_power_mw"]), 2) if dc1 else 0.0,
        "total_available_gpus": total_avail_gpus,
        "offline_gpus_due_to_power": total_offline_gpus,
        "throttled_or_paused_workloads": throttled_or_paused,
        "delayed_purchase_orders": delayed_pos,
        "misconfigured_policies": misconfigured,
        "active_unauthorized_access_exposures": unauth_attempts,
        "at_risk_slas": at_risk_slas,
        "sla_penalty_exposure_usd": round(total_penalty_exposure, 2),
        "avg_workload_completion_hours": round(sum(completion_vals) / len(completion_vals), 2) if completion_vals else 4.2,
        "max_queue_latency_ms": round(max(latency_vals), 1) if latency_vals else 18.0,
    }


def capture_workload_state(wl: dict[str, Any]) -> dict[str, Any]:
    """Capture a complete, backward-compatible performance snapshot for a workload."""
    return {
        "workload_id": wl.get("workload_id"),
        "allocated_gpus": int(wl.get("allocated_gpus", 0)),
        "required_gpus": int(wl.get("required_gpus", 0)),
        "datacenter_id": wl.get("datacenter_id"),
        "workload_completion_hours": round(float(wl.get("workload_completion_hours", 4.2)), 2),
        "queue_latency_ms": round(float(wl.get("queue_latency_ms", 18.0)), 1),
        "workload_status": wl.get("status", "running"),
        "measurement_timestamp": wl.get("measurement_timestamp") or utc_now_iso(),
    }


def simulate_workload_reallocation(
    store: TenantStore,
    company_id: str,
    workload_id: str,
    target_datacenter_id: str = "dc-frankfurt-2",
    completion_recovery_factor: float = 0.52,
    latency_recovery_factor: float = 0.24,
) -> dict[str, Any]:
    """Deterministic workload recovery simulator for GPU reallocation to a healthy datacenter."""
    wl = store.get_doc(company_id, "workloads", workload_id)
    if not wl:
        return {
            "ok": False,
            "before_state": {},
            "after_state": {},
            "error": f"Target workload '{workload_id}' not found.",
        }

    before_state = capture_workload_state(wl)
    target_dc = store.get_doc(company_id, "datacenters", target_datacenter_id)
    if not target_dc or target_dc.get("status") != "nominal":
        return {
            "ok": False,
            "before_state": before_state,
            "after_state": before_state,
            "error": f"Destination datacenter '{target_datacenter_id}' is missing or unhealthy.",
        }

    gpu_pools = store.list_collection(company_id, "gpu_inventory")
    target_pool = next((g for g in gpu_pools if g.get("datacenter_id") == target_datacenter_id), None)
    if not target_pool:
        return {
            "ok": False,
            "before_state": before_state,
            "after_state": before_state,
            "error": f"No GPU pool available in destination datacenter '{target_datacenter_id}'.",
        }

    needed_gpus = int(wl.get("required_gpus", wl.get("allocated_gpus", 32)))
    if target_dc.get("datacenter_id") != wl.get("datacenter_id"):
        if int(target_pool.get("available_units", 0)) < needed_gpus:
            return {
                "ok": False,
                "before_state": before_state,
                "after_state": before_state,
                "error": (
                    f"Insufficient GPU capacity in '{target_datacenter_id}': "
                    f"available={target_pool.get('available_units', 0)}, required={needed_gpus}."
                ),
            }
        # Release GPUs from source pool if present
        source_pool = next((g for g in gpu_pools if g.get("datacenter_id") == wl.get("datacenter_id")), None)
        if source_pool:
            released = min(int(source_pool.get("allocated_units", 0)), int(wl.get("allocated_gpus", 0)))
            source_pool["allocated_units"] = max(0, int(source_pool.get("allocated_units", 0)) - released)
            usable_src = int(source_pool.get("total_units", 0)) - int(source_pool.get("offline_due_to_power", 0))
            source_pool["available_units"] = max(0, usable_src - int(source_pool["allocated_units"]))
            store.put_doc(company_id, "gpu_inventory", source_pool["gpu_id"], source_pool)

        # Allocate on destination pool
        target_pool["allocated_units"] = min(
            int(target_pool.get("total_units", 0)),
            int(target_pool.get("allocated_units", 0)) + needed_gpus,
        )
        usable_tgt = int(target_pool.get("total_units", 0)) - int(target_pool.get("offline_due_to_power", 0))
        target_pool["available_units"] = max(0, usable_tgt - int(target_pool["allocated_units"]))
        store.put_doc(company_id, "gpu_inventory", target_pool["gpu_id"], target_pool)

    before_comp = before_state["workload_completion_hours"]
    before_lat = before_state["queue_latency_ms"]
    after_comp = round(max(4.1, before_comp * completion_recovery_factor), 2) if before_comp > 4.5 else before_comp
    after_lat = round(max(17.5, before_lat * latency_recovery_factor), 1) if before_lat > 22.0 else before_lat

    wl["datacenter_id"] = target_datacenter_id
    wl["allocated_gpus"] = needed_gpus
    wl["status"] = "running"
    wl["workload_completion_hours"] = after_comp
    wl["queue_latency_ms"] = after_lat
    wl["measurement_timestamp"] = utc_now_iso()
    store.put_doc(company_id, "workloads", workload_id, wl)

    after_state = capture_workload_state(wl)
    return {
        "ok": True,
        "before_state": before_state,
        "after_state": after_state,
        "summary": (
            f"Reallocated {workload_id} from {before_state['datacenter_id']} to {target_datacenter_id} "
            f"({after_state['allocated_gpus']} GPUs); completion {before_comp}h -> {after_comp}h, "
            f"queue latency {before_lat}ms -> {after_lat}ms."
        ),
    }


def inject_crisis(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
    trigger_power_disruption: bool = True,
    trigger_gpu_delay: bool = True,
    trigger_security_misconfig: bool = True,
    severity: SeverityLevel = "high",
) -> dict[str, Any]:
    """Mutate simulation state deterministically for the selected crisis conditions."""
    before_snapshot = capture_metrics_snapshot(store, company_id)
    factor = SEVERITY_FACTOR[severity]
    sim_prov = ProvenanceMeta(
        source_system="gosqr-crisis-simulator",
        source_ref=f"crisis-{severity}",
        synthetic=True,
        reliability_score=1.0,
    ).model_dump()

    injected: list[str] = []
    created_incidents: list[dict[str, Any]] = []

    # Clear prior active simulation incidents before injecting fresh crisis
    store.clear_collection(company_id, "incidents")

    if trigger_power_disruption:
        injected.append("power_disruption")
        dc1 = store.get_doc(company_id, "datacenters", "dc-austin-1")
        if dc1:
            reduced_mw = round(float(dc1["total_power_mw"]) * (1.0 - factor), 2)
            dc1["available_power_mw"] = reduced_mw
            dc1["status"] = "critical" if factor >= 0.5 else "power_constrained"
            store.put_doc(company_id, "datacenters", "dc-austin-1", dc1)

        gpu1 = store.get_doc(company_id, "gpu_inventory", "gpu-pool-dc1-h100")
        if gpu1:
            offline = int(round(int(gpu1["total_units"]) * factor))
            usable = max(0, int(gpu1["total_units"]) - offline)
            gpu1["offline_due_to_power"] = offline
            gpu1["available_units"] = max(0, usable - int(gpu1["allocated_units"]))
            gpu1["status"] = "critical"
            store.put_doc(company_id, "gpu_inventory", "gpu-pool-dc1-h100", gpu1)

        # Throttle workloads in DC-1 due to power deficit
        for wid in ("wl-meridian-fraud-inf", "wl-rnd-foundation-v4"):
            wl = store.get_doc(company_id, "workloads", wid)
            if wl:
                wl["allocated_gpus"] = max(8, int(wl["required_gpus"] * (1.0 - factor * 0.6)))
                wl["status"] = "throttled"
                store.put_doc(company_id, "workloads", wid, wl)

        # Mark Meridian SLA at risk and update finance penalty exposure
        sla = store.get_doc(company_id, "service_commitments", "sla-meridian-01")
        if sla:
            sla["current_projected_uptime_pct"] = 99.42
            sla["status"] = "at_risk"
            store.put_doc(company_id, "service_commitments", "sla-meridian-01", sla)

        fin = store.get_doc(company_id, "finance_records", "fin-infra-ops")
        if fin:
            fin["sla_penalty_exposure_usd"] = round(18500.0 * 8.0 * (factor / 0.5), 2)
            store.put_doc(company_id, "finance_records", "fin-infra-ops", fin)

        inc = Incident(
            incident_id="inc-power-dc1",
            company_id=company_id,
            title="[SIMULATED] Austin DC-1 Substation Power Capacity Drop",
            category="power_disruption",
            severity=severity,
            affected_entity_ids=["dc-austin-1", "gpu-pool-dc1-h100", "wl-meridian-fraud-inf", "wl-rnd-foundation-v4"],
            affected_departments=["infrastructure", "research_development", "customer_operations", "finance"],
            independent_condition=False,
            description=(
                f"Simulated substation fault reduced Austin Core DC-1 available power by "
                f"{int(factor * 100)}%, taking {int(round(128 * factor))} H100 GPUs offline and throttling workloads."
            ),
            provenance=sim_prov,
        ).model_dump()
        store.put_doc(company_id, "incidents", inc["incident_id"], inc)
        created_incidents.append(inc)

    if trigger_gpu_delay:
        injected.append("gpu_supply_delay")
        po = store.get_doc(company_id, "purchase_orders", "po-gpu-2026-884")
        if po:
            po["delay_days"] = 14 if factor >= 0.5 else 7
            po["status"] = "delayed"
            store.put_doc(company_id, "purchase_orders", "po-gpu-2026-884", po)

        sup = store.get_doc(company_id, "suppliers", "sup-apex-silicon")
        if sup:
            sup["status"] = "delayed"
            store.put_doc(company_id, "suppliers", "sup-apex-silicon", sup)

        inc = Incident(
            incident_id="inc-gpu-po-delay",
            company_id=company_id,
            title="[SIMULATED] Apex Silicon 32x H100 Delivery Delay (PO-2026-884)",
            category="gpu_supply_delay",
            severity=severity,
            affected_entity_ids=["sup-apex-silicon", "po-gpu-2026-884", "gpu-pool-dc1-h100", "wl-rnd-foundation-v4"],
            affected_departments=["procurement", "infrastructure", "research_development", "finance"],
            independent_condition=False,
            description=(
                "Simulated supplier customs/wafer bottleneck delayed 32x H100 expansion GPUs by 14 days, "
                "preventing capacity relief for Nexus-Core v4 training."
            ),
            provenance=sim_prov,
        ).model_dump()
        store.put_doc(company_id, "incidents", inc["incident_id"], inc)
        created_incidents.append(inc)

    if trigger_security_misconfig:
        injected.append("security_exposure")
        pol = store.get_doc(company_id, "security_policies", "pol-migration-svc")
        if pol:
            pol["allowed_scopes"] = [
                "compute.workloads.read",
                "compute.scheduler.write",
                "finance.ledger.read_all",
                "customer.pii.export",
            ]
            pol["least_privilege_compliant"] = False
            pol["misconfigured"] = True
            pol["risk_level"] = "critical"
            pol["updated_at"] = utc_now_iso()
            store.put_doc(company_id, "security_policies", "pol-migration-svc", pol)

        evt_id = f"acc-{uuid4().hex[:8]}"
        acc_evt = AccessEvent(
            event_id=evt_id,
            company_id=company_id,
            principal_name="svc-workload-migrator@nexus-synthetic.iam",
            target_resource="companies/nexus-tech/finance_records/*",
            action="READ_SENSITIVE_LEDGER",
            authorized=False,
            blocked=False,
            reason="Overly permissive migration policy allowed unauthorized read attempt on finance ledger.",
            provenance=sim_prov,
        ).model_dump()
        store.put_doc(company_id, "access_events", evt_id, acc_evt)

        inc = Incident(
            incident_id="inc-sec-misconfig",
            company_id=company_id,
            title="[SIMULATED] Independent Service-Account Over-Permission & Access Exposure",
            category="security_exposure",
            severity="critical",
            affected_entity_ids=["pol-migration-svc"],
            affected_departments=["security_compliance", "it_operations", "finance"],
            independent_condition=True,
            description=(
                "Independent simulated condition during workload migration: svc-workload-migrator received "
                "excessive finance/customer scopes and attempted unauthorized access. Not caused by power loss."
            ),
            provenance=sim_prov,
        ).model_dump()
        store.put_doc(company_id, "incidents", inc["incident_id"], inc)
        created_incidents.append(inc)

    sim_run = SimulationRun(
        run_id="sim-active",
        company_id=company_id,
        status="running",
        severity=severity,
        injected_conditions=injected,
        before_snapshot=before_snapshot,
        started_at=utc_now_iso(),
    ).model_dump()
    store.put_doc(company_id, "simulation_runs", "sim-active", sim_run)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=actor_uid,
        actor_role="company_admin",
        action="CRISIS_INJECTED",
        resource_type="simulation_run",
        resource_id="sim-active",
        details={"severity": severity, "conditions": injected},
    )

    return {
        "simulation": sim_run,
        "incidents": created_incidents,
        "after_injection_metrics": capture_metrics_snapshot(store, company_id),
    }


def control_simulation(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
    command: str,
) -> dict[str, Any]:
    if command == "reset":
        if company_id == NEXUS_COMPANY_ID:
            seed_nexus_technologies(store)
        else:
            store.clear_collection(company_id, "incidents")
            store.clear_collection(company_id, "recovery_plans")
            store.clear_collection(company_id, "approvals")
            store.clear_collection(company_id, "verification_results")
        return {"status": "reset", "metrics": capture_metrics_snapshot(store, company_id)}

    sim = store.get_doc(company_id, "simulation_runs", "sim-active")
    if not sim:
        raise ValueError("No active simulation run found.")
    if command == "pause":
        sim["status"] = "paused"
    elif command == "resume":
        sim["status"] = "running"
    else:
        raise ValueError(f"Unsupported simulation command: {command}")
    sim["updated_at"] = utc_now_iso()
    store.put_doc(company_id, "simulation_runs", "sim-active", sim)
    store.append_audit_log(
        company_id=company_id,
        actor_uid=actor_uid,
        actor_role="company_admin",
        action=f"SIMULATION_{command.upper()}",
        resource_type="simulation_run",
        resource_id="sim-active",
    )
    return {"status": sim["status"], "simulation": sim}
