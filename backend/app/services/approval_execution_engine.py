"""Human Approval Policy Layer & Controlled Simulation Execution Engine."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.models.domain import ApprovalRecord, TenantRole, utc_now_iso
from app.services.simulation_engine import simulate_workload_reallocation
from app.services.store import TenantStore

APPROVER_ROLES: set[TenantRole] = {
    "dept_manager",
    "finance_controller",
    "operations_director",
    "company_admin",
}


def submit_for_approval(
    store: TenantStore,
    company_id: str,
    plan_id: str,
    strategy_id: str,
    requested_by_uid: str,
    risk_tier: str = "high",
) -> dict[str, Any]:
    plan = store.get_doc(company_id, "recovery_plans", plan_id)
    if not plan:
        raise ValueError(f"Recovery plan {plan_id} not found.")

    approval_id = f"apr-{uuid4().hex[:8]}"
    record = ApprovalRecord(
        approval_id=approval_id,
        company_id=company_id,
        plan_id=plan_id,
        strategy_id=strategy_id,
        risk_tier=risk_tier if risk_tier in ("low", "medium", "high", "critical") else "high",
        requested_by_uid=requested_by_uid,
        status="pending_approval",
        action_history=[
            {
                "action": "submitted",
                "actor_uid": requested_by_uid,
                "timestamp": utc_now_iso(),
                "note": f"Submitted strategy {strategy_id} for human approval.",
            }
        ],
    ).model_dump()
    store.put_doc(company_id, "approvals", approval_id, record)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=requested_by_uid,
        actor_role="analyst",
        action="APPROVAL_REQUESTED",
        resource_type="approval",
        resource_id=approval_id,
        details={"plan_id": plan_id, "strategy_id": strategy_id},
    )
    return record


def decide_approval(
    store: TenantStore,
    company_id: str,
    approval_id: str,
    approver_uid: str,
    approver_role: str,
    decision: str,
    rationale: str = "",
) -> dict[str, Any]:
    if approver_role not in APPROVER_ROLES:
        raise PermissionError(
            f"Role '{approver_role}' is not authorized to approve recovery actions."
        )
    if approver_uid.startswith("ai-") or approver_role == "ai_model":
        raise PermissionError("AI models are strictly prohibited from approving actions.")

    record = store.get_doc(company_id, "approvals", approval_id)
    if not record:
        raise ValueError(f"Approval {approval_id} not found.")
    if record["status"] != "pending_approval":
        raise ValueError(f"Approval {approval_id} is already in status '{record['status']}'.")

    if decision not in ("approved", "rejected", "changes_requested"):
        raise ValueError("Decision must be 'approved', 'rejected', or 'changes_requested'.")

    record["status"] = decision
    record["approver_uid"] = approver_uid
    record["approver_role"] = approver_role
    record["rationale"] = rationale
    record["updated_at"] = utc_now_iso()
    record["action_history"].append(
        {
            "action": decision,
            "actor_uid": approver_uid,
            "actor_role": approver_role,
            "rationale": rationale,
            "timestamp": utc_now_iso(),
        }
    )
    store.put_doc(company_id, "approvals", approval_id, record)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=approver_uid,
        actor_role=approver_role,
        action=f"APPROVAL_{decision.upper()}",
        resource_type="approval",
        resource_id=approval_id,
        details={"rationale": rationale},
    )
    return record


def execute_approved_plan(
    store: TenantStore,
    company_id: str,
    approval_id: str,
    executor_uid: str,
    executor_role: str,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Execute real state mutations inside the controlled simulator ONLY after human approval."""
    if executor_role not in APPROVER_ROLES:
        raise PermissionError(f"Role '{executor_role}' cannot execute recovery plans.")

    approval = store.get_doc(company_id, "approvals", approval_id)
    if not approval:
        raise ValueError(f"Approval {approval_id} not found.")

    # Idempotency guard: prevent duplicate execution of an already-executed approval
    if approval["status"] == "executed":
        existing_actions = [
            a for a in store.list_collection(company_id, "actions") if a.get("plan_id") == approval["plan_id"]
        ]
        return {"approval": approval, "executed_actions": existing_actions, "idempotent_replay": True}

    if approval["status"] != "approved":
        raise PermissionError(
            f"Execution blocked: approval {approval_id} status is '{approval['status']}', expected 'approved'."
        )

    if idempotency_key:
        prior = store.get_doc(company_id, "actions", f"idem-{idempotency_key}")
        if prior:
            return {"approval": approval, "executed_actions": [prior], "idempotent_replay": True}

    plan = store.get_doc(company_id, "recovery_plans", approval["plan_id"])
    if not plan:
        raise ValueError(f"Recovery plan {approval['plan_id']} not found.")

    strategy = next(
        (s for s in plan["strategies"] if s["strategy_id"] == approval["strategy_id"]),
        None,
    )
    if not strategy:
        raise ValueError(f"Strategy {approval['strategy_id']} not found in plan.")

    executed_actions: list[dict[str, Any]] = []
    failed_actions: list[dict[str, Any]] = []

    for act in strategy["actions"]:
        atype = act["action_type"]
        before_state: dict[str, Any] = {}
        after_state: dict[str, Any] = {}
        execution_status = "executed"
        execution_result = "Completed successfully."

        if act.get("simulate_failure"):
            execution_status = "failed"
            execution_result = str(
                act.get("failure_reason")
                or f"Action '{atype}' failed pre-execution safety or target health check."
            )
        elif atype == "restrict_service_account":
            pol = store.get_doc(company_id, "security_policies", "pol-migration-svc")
            if not pol:
                execution_status = "failed"
                execution_result = "Target security policy 'pol-migration-svc' not found."
            else:
                before_state = {
                    "allowed_scopes": list(pol.get("allowed_scopes", [])),
                    "least_privilege_compliant": pol.get("least_privilege_compliant"),
                    "misconfigured": pol.get("misconfigured"),
                }
                pol["allowed_scopes"] = ["compute.workloads.read", "compute.scheduler.write"]
                pol["least_privilege_compliant"] = True
                pol["misconfigured"] = False
                pol["risk_level"] = "low"
                pol["updated_at"] = utc_now_iso()
                store.put_doc(company_id, "security_policies", "pol-migration-svc", pol)
                after_state = {
                    "allowed_scopes": list(pol["allowed_scopes"]),
                    "least_privilege_compliant": True,
                    "misconfigured": False,
                }
                execution_result = "Restricted svc-workload-migrator to least-privilege scopes."

        elif atype == "revoke_excessive_permissions":
            events = [e for e in store.list_collection(company_id, "access_events") if not e.get("authorized", True)]
            before_state = {"unblocked_unauthorized_events": sum(1 for e in events if not e.get("blocked", False))}
            for evt in events:
                evt["blocked"] = True
                evt["reason"] = f"{evt['reason']} [MITIGATED & REVOKED]"
                store.put_doc(company_id, "access_events", evt["event_id"], evt)
            after_state = {"unblocked_unauthorized_events": 0, "revoked_count": len(events)}
            execution_result = f"Revoked and blocked {len(events)} unauthorized access event(s)."

        elif atype == "reschedule_non_critical_jobs":
            wl = store.get_doc(company_id, "workloads", "wl-rnd-experimental-ablation")
            gpu2 = store.get_doc(company_id, "gpu_inventory", "gpu-pool-dc2-h100")
            if not wl and not gpu2:
                execution_status = "failed"
                execution_result = "Target R&D workload and DC-2 GPU pool not found."
            else:
                if wl:
                    before_state["workload_status"] = wl.get("status")
                    before_state["allocated_gpus"] = wl.get("allocated_gpus")
                    wl["allocated_gpus"] = 0
                    wl["status"] = "rescheduled"
                    store.put_doc(company_id, "workloads", "wl-rnd-experimental-ablation", wl)
                    after_state["workload_status"] = "rescheduled"
                    after_state["allocated_gpus"] = 0
                if gpu2:
                    before_state["dc2_available_units"] = gpu2.get("available_units")
                    gpu2["allocated_units"] = max(0, int(gpu2["allocated_units"]) - 24)
                    gpu2["available_units"] = int(gpu2["total_units"]) - int(gpu2["allocated_units"])
                    store.put_doc(company_id, "gpu_inventory", "gpu-pool-dc2-h100", gpu2)
                    after_state["dc2_available_units"] = gpu2["available_units"]
                execution_result = "Rescheduled non-critical R&D ablation job and reclaimed 24 GPUs."

        elif atype == "adjust_power_allocation":
            dc1 = store.get_doc(company_id, "datacenters", "dc-austin-1")
            gpu1 = store.get_doc(company_id, "gpu_inventory", "gpu-pool-dc1-h100")
            if not dc1:
                execution_status = "failed"
                execution_result = "Target datacenter 'dc-austin-1' not found."
            else:
                before_state = {
                    "dc1_available_power_mw": dc1.get("available_power_mw"),
                    "dc1_status": dc1.get("status"),
                }
                dc1["available_power_mw"] = round(
                    min(float(dc1["total_power_mw"]), float(dc1["available_power_mw"]) + 3.6),
                    2,
                )
                dc1["status"] = "nominal" if float(dc1["available_power_mw"]) >= 9.0 else "power_constrained"
                store.put_doc(company_id, "datacenters", "dc-austin-1", dc1)
                after_state = {
                    "dc1_available_power_mw": dc1["available_power_mw"],
                    "dc1_status": dc1["status"],
                }
                if gpu1:
                    before_state["gpu1_offline_due_to_power"] = gpu1.get("offline_due_to_power")
                    restored = min(int(gpu1["offline_due_to_power"]), 38)
                    gpu1["offline_due_to_power"] = max(0, int(gpu1["offline_due_to_power"]) - restored)
                    usable = int(gpu1["total_units"]) - int(gpu1["offline_due_to_power"])
                    gpu1["available_units"] = max(0, usable - int(gpu1["allocated_units"]))
                    gpu1["status"] = "healthy" if gpu1["available_units"] >= 16 else "constrained"
                    store.put_doc(company_id, "gpu_inventory", "gpu-pool-dc1-h100", gpu1)
                    after_state["gpu1_offline_due_to_power"] = gpu1["offline_due_to_power"]
                execution_result = f"Adjusted DC-1 power allocation to {dc1['available_power_mw']} MW."

        elif atype == "prioritize_customer_workloads":
            before_wls: dict[str, Any] = {}
            after_wls: dict[str, Any] = {}
            for wid in ("wl-meridian-fraud-inf", "wl-helix-diagnostics-inf"):
                wl = store.get_doc(company_id, "workloads", wid)
                if wl:
                    before_wls[wid] = wl.get("status")
                    wl["allocated_gpus"] = wl["required_gpus"]
                    wl["status"] = "running"
                    store.put_doc(company_id, "workloads", wid, wl)
                    after_wls[wid] = "running"
            before_state["workloads"] = before_wls
            after_state["workloads"] = after_wls
            sla = store.get_doc(company_id, "service_commitments", "sla-meridian-01")
            if sla:
                before_state["sla_status"] = sla.get("status")
                sla["current_projected_uptime_pct"] = 99.97
                sla["status"] = "met"
                store.put_doc(company_id, "service_commitments", "sla-meridian-01", sla)
                after_state["sla_status"] = "met"
            fin = store.get_doc(company_id, "finance_records", "fin-infra-ops")
            if fin:
                before_state["sla_penalty_exposure_usd"] = fin.get("sla_penalty_exposure_usd")
                fin["sla_penalty_exposure_usd"] = 0.0
                fin["actual_spend_usd"] = round(float(fin["actual_spend_usd"]) + 22000.0, 2)
                store.put_doc(company_id, "finance_records", "fin-infra-ops", fin)
                after_state["sla_penalty_exposure_usd"] = 0.0
            execution_result = "Restored customer-critical inference SLAs and cleared penalty exposure."

        elif atype == "reallocate_gpu_workloads":
            target_wl_id = str(act.get("target_entity_id") or "wl-rnd-foundation-v4")
            target_dc_id = str(act.get("parameters", {}).get("target_datacenter_id", "dc-frankfurt-2"))
            sim_res = simulate_workload_reallocation(
                store=store,
                company_id=company_id,
                workload_id=target_wl_id,
                target_datacenter_id=target_dc_id,
            )
            before_state = sim_res["before_state"]
            after_state = sim_res["after_state"]
            if not sim_res["ok"]:
                execution_status = "failed"
                execution_result = sim_res["error"]
            else:
                execution_result = sim_res["summary"]

        elif atype == "expedite_gpu_po":
            po = store.get_doc(company_id, "purchase_orders", "po-gpu-2026-884")
            if not po:
                execution_status = "failed"
                execution_result = "Target purchase order 'po-gpu-2026-884' not found."
            else:
                before_state = {"delay_days": po.get("delay_days"), "status": po.get("status")}
                po["delay_days"] = 2
                po["status"] = "expedited"
                store.put_doc(company_id, "purchase_orders", "po-gpu-2026-884", po)
                after_state = {"delay_days": 2, "status": "expedited"}
                sup = store.get_doc(company_id, "suppliers", "sup-apex-silicon")
                if sup:
                    sup["status"] = "active"
                    store.put_doc(company_id, "suppliers", "sup-apex-silicon", sup)
                execution_result = "Expedited GPU purchase order po-gpu-2026-884 (delay reduced to 2 days)."

        else:
            execution_status = "failed"
            execution_result = f"Unsupported action handler '{atype}'."

        act_record = {
            **act,
            "plan_id": approval["plan_id"],
            "approval_id": approval_id,
            "incident_ids": list(act.get("evidence_supporting", [])),
            "approval_status": approval["status"],
            "status": execution_status,
            "execution_status": execution_status,
            "execution_result": execution_result,
            "before_state": before_state,
            "after_state": after_state,
            "verification_result": "pending_verification",
            "executed_at": utc_now_iso(),
        }
        store.put_doc(company_id, "actions", act["action_id"], act_record)
        executed_actions.append(act_record)
        if execution_status == "failed":
            failed_actions.append(act_record)
            store.append_audit_log(
                company_id=company_id,
                actor_uid=executor_uid,
                actor_role=executor_role,
                action="EXECUTION_ACTION_FAILED",
                resource_type="action",
                resource_id=act["action_id"],
                details={"action_type": atype, "reason": execution_result},
            )

    # Mark open incidents resolved/mitigated ONLY if no actions failed
    executed_types = {a["action_type"] for a in executed_actions if a["status"] == "executed"}
    if not failed_actions:
        for inc in store.list_collection(company_id, "incidents"):
            if inc.get("category") in ("power_disruption", "security_exposure", "operational"):
                inc["status"] = "resolved"
            elif inc.get("category") == "gpu_supply_delay" and "expedite_gpu_po" in executed_types:
                inc["status"] = "resolved"
            else:
                inc["status"] = "mitigating"
            store.put_doc(company_id, "incidents", inc["incident_id"], inc)

    if failed_actions and len(failed_actions) == len(executed_actions):
        approval["status"] = "failed"
    elif failed_actions:
        approval["status"] = "partially_failed"
    else:
        approval["status"] = "executed"

    approval["updated_at"] = utc_now_iso()
    approval["action_history"].append(
        {
            "action": approval["status"],
            "actor_uid": executor_uid,
            "timestamp": utc_now_iso(),
            "executed_count": len(executed_actions) - len(failed_actions),
            "failed_count": len(failed_actions),
        }
    )
    store.put_doc(company_id, "approvals", approval_id, approval)

    sim = store.get_doc(company_id, "simulation_runs", "sim-active")
    if sim:
        sim["status"] = "recovered" if not failed_actions else "execution_failed"
        sim["updated_at"] = utc_now_iso()
        store.put_doc(company_id, "simulation_runs", "sim-active", sim)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=executor_uid,
        actor_role=executor_role,
        action="SIMULATION_ACTIONS_EXECUTED" if not failed_actions else "SIMULATION_EXECUTION_FAILED",
        resource_type="approval",
        resource_id=approval_id,
        details={
            "executed_actions": [a["action_type"] for a in executed_actions if a["status"] == "executed"],
            "failed_actions": [a["action_type"] for a in failed_actions],
        },
    )
    return {"approval": approval, "executed_actions": executed_actions, "failed_actions": failed_actions}
