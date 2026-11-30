"""User-Initiated Enterprise Problem Intake & Entity-Linking Engine."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from app.models.domain import DepartmentDomain, Incident, ProvenanceMeta, SeverityLevel, utc_now_iso
from app.services.dependency_engine import traverse_downstream
from app.services.monitoring_engine import get_monitoring_state
from app.services.store import TenantStore


def create_user_problem(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
    title: str,
    description: str,
    department: DepartmentDomain,
    severity: SeverityLevel = "high",
    entity_id: str | None = None,
    category_override: str | None = None,
    current_metric: float | None = None,
    expected_metric: float | None = None,
    source_mode: str = "simulated",
    evidence_note: str | None = None,
) -> dict[str, Any]:
    """
    Create a structured incident from a user's live problem submission,
    update the affected operational metric in the store, and publish to monitoring.
    """
    lower = f"{title} {description}".lower()

    category: str = category_override or "operational"
    if not category_override:
        if any(k in lower for k in ("power", "mw", "substation", "cooling", "outage")):
            category = "power_disruption"
        elif any(k in lower for k in ("gpu", "supplier", "shipment", "delivery", "po-", "procurement")):
            category = "gpu_supply_delay"
        elif any(k in lower for k in ("security", "iam", "permission", "unauthorized", "leak", "breach")):
            category = "security_exposure"

    linked_entity = entity_id
    if not linked_entity:
        if category == "gpu_supply_delay":
            linked_entity = "po-gpu-2026-884"
        elif category == "power_disruption":
            linked_entity = "dc-austin-1"
        elif category == "security_exposure":
            linked_entity = "pol-migration-svc"
        elif department == "finance":
            linked_entity = "fin-infra-ops"
        elif department == "customer_operations":
            linked_entity = "sla-meridian-01"
        elif department == "research_development":
            linked_entity = "wl-rnd-foundation-v4"
        else:
            linked_entity = "dc-austin-1"

    # Update actual operational state based on reported metric
    if linked_entity == "dc-austin-1" and current_metric is not None:
        dc = store.get_doc(company_id, "datacenters", "dc-austin-1")
        if dc:
            dc["available_power_mw"] = float(current_metric)
            dc["status"] = "critical" if float(current_metric) < 8.0 else "power_constrained"
            store.put_doc(company_id, "datacenters", "dc-austin-1", dc)
    elif linked_entity == "po-gpu-2026-884" and current_metric is not None:
        po = store.get_doc(company_id, "purchase_orders", "po-gpu-2026-884")
        if po:
            po["delay_days"] = int(current_metric)
            po["status"] = "delayed" if int(current_metric) > 0 else "in_transit"
            store.put_doc(company_id, "purchase_orders", "po-gpu-2026-884", po)
    elif linked_entity == "fin-infra-ops" and current_metric is not None:
        fin = store.get_doc(company_id, "finance_records", "fin-infra-ops")
        if fin:
            fin["actual_spend_usd"] = float(current_metric)
            store.put_doc(company_id, "finance_records", "fin-infra-ops", fin)

    traversal = traverse_downstream(store, company_id, linked_entity)
    affected_depts: list[DepartmentDomain] = [department]
    if traversal.get("found"):
        for d in traversal.get("affected_departments", []):
            if d not in affected_depts:
                affected_depts.append(d)

    metric_context = ""
    if current_metric is not None or expected_metric is not None:
        metric_context = f" [Observed={current_metric}, Expected={expected_metric}]"

    inc_id = f"inc-user-{uuid4().hex[:8]}"
    is_sim = source_mode != "real_source"
    inc = Incident(
        incident_id=inc_id,
        company_id=company_id,
        title=title.strip() or "[USER REPORTED] Enterprise Operational Problem",
        category=category if category in ("power_disruption", "gpu_supply_delay", "security_exposure", "operational") else "operational",
        severity=severity,
        affected_entity_ids=[linked_entity],
        affected_departments=affected_depts,
        independent_condition=(category == "security_exposure"),
        description=description.strip()
        + metric_context
        + (f" [Evidence: {evidence_note}]" if evidence_note else ""),
        status="open",
        provenance=ProvenanceMeta(
            source_system="user-problem-intake",
            source_ref=actor_uid,
            synthetic=is_sim,
        ),
    ).model_dump()
    inc["origin"] = "user_created"
    inc["source_mode"] = source_mode
    store.put_doc(company_id, "incidents", inc_id, inc)

    # Publish into monitoring pipeline event stream
    mon_state = get_monitoring_state(store, company_id)
    stream_entry = {
        "event_id": f"usr-{uuid4().hex[:8]}",
        "timestamp": utc_now_iso(),
        "source": "user_created_problem",
        "synthetic": is_sim,
        "event_type": f"user_{category}",
        "department": department,
        "entity_id": linked_entity,
        "metric_name": "reported_metric",
        "value": current_metric if current_metric is not None else severity,
        "threshold": expected_metric,
        "description": inc["description"],
    }
    stream = list(mon_state.get("event_stream", []))
    stream.insert(0, stream_entry)
    mon_state["event_stream"] = stream[:25]
    mon_state["events_processed"] = int(mon_state.get("events_processed", 0)) + 1
    mon_state["last_event_at"] = utc_now_iso()
    store.put_doc(company_id, "simulation_runs", "monitoring-state", mon_state)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=actor_uid,
        actor_role="analyst",
        action="USER_PROBLEM_CREATED",
        resource_type="incident",
        resource_id=inc_id,
        details={
            "category": category,
            "linked_entity": linked_entity,
            "affected_depts": affected_depts,
            "source_mode": source_mode,
        },
    )
    return {"incident": inc, "traversal": traversal, "monitoring": mon_state}
