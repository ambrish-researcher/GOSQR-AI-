"""Backend-Authoritative Monitoring & Autonomous Problem Discovery Engine."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import numpy as np

from app.models.domain import DepartmentDomain, Incident, ProvenanceMeta, SeverityLevel, utc_now_iso
from app.services.connectors import SyntheticNexusConnector, get_connector_inventory
from app.services.dependency_engine import traverse_downstream
from app.services.store import TenantStore

METRIC_THRESHOLDS: dict[str, dict[str, Any]] = {
    "dc1_available_power_mw": {"op": "lt", "value": 9.5, "severity": "high", "category": "power_disruption"},
    "inference_p99_latency_ms": {"op": "gt", "value": 45.0, "severity": "high", "category": "operational"},
    "delay_days": {"op": "gt", "value": 2.0, "severity": "medium", "category": "gpu_supply_delay"},
    "unexpected_scope_count": {"op": "gt", "value": 0.0, "severity": "critical", "category": "security_exposure"},
    "pdu_temp_c": {"op": "gt", "value": 40.0, "severity": "medium", "category": "power_disruption"},
}

DEFAULT_BASELINES: dict[str, list[float]] = {
    "dc1_available_power_mw": [11.8, 12.0, 11.7, 11.9, 11.6],
    "gpu_utilization_pct": [73.0, 75.0, 74.5, 72.8, 76.0],
    "workload_completion_hours": [4.1, 4.3, 4.0, 4.2, 4.4],
    "queue_latency_ms": [17.0, 19.0, 18.2, 17.5, 18.8],
    "inference_p99_latency_ms": [32.0, 34.0, 33.5, 35.0, 34.2],
    "hourly_burn_usd": [22000.0, 22400.0, 21900.0, 22100.0, 22300.0],
    "pdu_temp_c": [34.0, 34.5, 34.2, 34.8, 34.1],
}


def get_monitoring_state(store: TenantStore, company_id: str) -> dict[str, Any]:
    state = store.get_doc(company_id, "simulation_runs", "monitoring-state")
    if not state:
        state = {
            "run_id": "monitoring-state",
            "company_id": company_id,
            "mode": "synthetic_live",
            "status": "active",
            "interval_seconds": 15,
            "seed": 42,
            "event_cursor": 0,
            "tick_count": 0,
            "events_processed": 0,
            "anomalies_detected": 0,
            "confirmed_incidents_count": 0,
            "suppressed_duplicates": 0,
            "last_event_at": utc_now_iso(),
            "processed_event_keys": [],
            "metric_baselines": {k: list(v) for k, v in DEFAULT_BASELINES.items()},
            "event_stream": [],
            "connectors": get_connector_inventory(),
        }
        store.put_doc(company_id, "simulation_runs", "monitoring-state", state)
    else:
        state.setdefault("mode", "synthetic_live")
        state.setdefault("interval_seconds", 15)
        state.setdefault("seed", 42)
        state.setdefault("event_cursor", int(state.get("tick_count", 0)))
        state.setdefault("anomalies_detected", 0)
        state.setdefault("confirmed_incidents_count", 0)
        state.setdefault("suppressed_duplicates", 0)
        state.setdefault("processed_event_keys", [])
        state.setdefault("metric_baselines", {k: list(v) for k, v in DEFAULT_BASELINES.items()})
        state.setdefault("connectors", get_connector_inventory())
    return state


def configure_monitoring_mode(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
    mode: str,
    interval_seconds: int = 15,
) -> dict[str, Any]:
    if mode not in ("synthetic_live", "external_integration"):
        raise ValueError("Mode must be 'synthetic_live' or 'external_integration'.")
    state = get_monitoring_state(store, company_id)
    state["mode"] = mode
    state["interval_seconds"] = max(5, min(300, int(interval_seconds)))
    state["updated_at"] = utc_now_iso()
    store.put_doc(company_id, "simulation_runs", "monitoring-state", state)
    store.append_audit_log(
        company_id,
        actor_uid,
        "system",
        "MONITORING_MODE_UPDATED",
        "monitoring",
        "monitoring-state",
        {"mode": mode, "interval_seconds": state["interval_seconds"]},
    )
    return state


def control_monitoring(
    store: TenantStore, company_id: str, actor_uid: str, command: str
) -> dict[str, Any]:
    state = get_monitoring_state(store, company_id)
    if command in ("start", "resume"):
        state["status"] = "active"
    elif command == "pause":
        state["status"] = "paused"
    else:
        raise ValueError(f"Unsupported monitoring command: {command}")
    state["updated_at"] = utc_now_iso()
    store.put_doc(company_id, "simulation_runs", "monitoring-state", state)
    store.append_audit_log(
        company_id, actor_uid, "system", f"MONITORING_{command.upper()}", "monitoring", "monitoring-state"
    )
    return state


def _evaluate_telemetry(
    metrics: dict[str, Any],
    baselines: dict[str, list[float]],
) -> dict[str, Any]:
    """
    Combine threshold checks, Z-score statistical deviation, trend slope, and
    cross-metric correlation to classify telemetry without needing predefined templates.
    """
    reasons: list[str] = []
    threshold_breaches: list[str] = []
    statistical_anomalies: list[str] = []
    cross_metric_flags: list[str] = []

    for m_name, raw_val in metrics.items():
        if not isinstance(raw_val, (int, float)):
            continue
        val = float(raw_val)

        # 1. Threshold check
        rule = METRIC_THRESHOLDS.get(m_name)
        if rule:
            if rule["op"] == "lt" and val < rule["value"]:
                threshold_breaches.append(f"{m_name}={val} < {rule['value']}")
            elif rule["op"] == "gt" and val > rule["value"]:
                threshold_breaches.append(f"{m_name}={val} > {rule['value']}")

        # 2. Historical baseline Z-score check
        history = baselines.get(m_name, [])
        if len(history) >= 4:
            arr = np.array(history[-15:], dtype=float)
            mean = float(np.mean(arr))
            std = float(np.std(arr))
            if std > 1e-6:
                z = abs(val - mean) / std
                if z >= 2.8:
                    statistical_anomalies.append(
                        f"{m_name}={val} deviates from baseline {mean:.2f} (z={z:.1f})"
                    )
            elif abs(val - mean) > max(1.0, abs(mean) * 0.25):
                statistical_anomalies.append(
                    f"{m_name}={val} shifted >25% from steady baseline {mean:.2f}"
                )

    # 3. Cross-metric correlation (unfamiliar relationship detection)
    gpu_util = metrics.get("gpu_utilization_pct")
    comp_hrs = metrics.get("workload_completion_hours")
    queue_ms = metrics.get("queue_latency_ms")
    if (
        isinstance(gpu_util, (int, float))
        and isinstance(comp_hrs, (int, float))
        and isinstance(queue_ms, (int, float))
    ):
        if 65.0 <= float(gpu_util) <= 85.0 and float(comp_hrs) >= 6.5 and float(queue_ms) >= 45.0:
            cross_metric_flags.append(
                f"Cross-metric divergence: GPU util appears normal ({gpu_util}%) while "
                f"completion_hours={comp_hrs}h and queue_latency={queue_ms}ms degraded simultaneously"
            )

    reasons.extend(threshold_breaches)
    reasons.extend(statistical_anomalies)
    reasons.extend(cross_metric_flags)

    # Determine discovery_state & confidence honestly
    if threshold_breaches and (statistical_anomalies or len(threshold_breaches) >= 2):
        discovery_state = "confirmed_incident"
        confidence = 0.92
    elif cross_metric_flags:
        discovery_state = "suspected_problem"
        confidence = 0.84
    elif threshold_breaches:
        discovery_state = "confirmed_incident"
        confidence = 0.86
    elif len(statistical_anomalies) >= 2:
        discovery_state = "suspected_problem"
        confidence = 0.78
    elif len(statistical_anomalies) == 1:
        discovery_state = "anomaly_detected"
        confidence = 0.58
    else:
        discovery_state = "normal"
        confidence = 0.95

    return {
        "discovery_state": discovery_state,
        "confidence": confidence,
        "reasons": reasons,
        "threshold_breaches": threshold_breaches,
        "statistical_anomalies": statistical_anomalies,
        "cross_metric_flags": cross_metric_flags,
    }


def _infer_category_and_severity(
    metrics: dict[str, Any],
    eval_res: dict[str, Any],
    fallback_category: str = "operational",
) -> tuple[str, SeverityLevel]:
    if "dc1_available_power_mw" in metrics and any("dc1_available_power_mw" in r for r in eval_res["reasons"]):
        return "power_disruption", "high"
    if "delay_days" in metrics and any("delay_days" in r for r in eval_res["reasons"]):
        return "gpu_supply_delay", "medium"
    if "unexpected_scope_count" in metrics and any("unexpected_scope_count" in r for r in eval_res["reasons"]):
        return "security_exposure", "critical"
    if eval_res["cross_metric_flags"]:
        return "operational", "high"
    if eval_res["discovery_state"] == "confirmed_incident":
        return fallback_category, "high"
    return fallback_category, "medium"


def process_monitoring_event(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
    custom_event: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Process an incoming or synthetic telemetry event:
    - Enforces idempotency via idempotency_key
    - Evaluates thresholds, rolling baselines, and cross-metric correlations
    - Correlates repeated equivalent signals into existing incident evidence_history
    - Updates persisted cursor and metric baselines
    """
    state = get_monitoring_state(store, company_id)
    if state["status"] != "active" and custom_event is None:
        return {"skipped": True, "reason": "Monitoring is paused.", "monitoring": state}

    if custom_event is None and state.get("mode") == "external_integration":
        return {
            "skipped": True,
            "reason": "External Integration Mode active; configure an external connector or switch to Synthetic Live Mode.",
            "monitoring": state,
        }

    if custom_event is None:
        cursor = int(state.get("event_cursor", 0))
        evt = SyntheticNexusConnector().fetch_next_telemetry(
            cursor=cursor, seed=int(state.get("seed", 42))
        )
        state["event_cursor"] = cursor + 1
    else:
        evt = dict(custom_event)

    idem_key = str(evt.get("idempotency_key") or evt.get("event_id") or f"evt-{uuid4().hex[:8]}")
    processed_keys: list[str] = list(state.get("processed_event_keys", []))
    if idem_key in processed_keys:
        return {
            "skipped": False,
            "idempotent_replay": True,
            "idempotency_key": idem_key,
            "monitoring": state,
        }

    processed_keys.append(idem_key)
    state["processed_event_keys"] = processed_keys[-100:]
    state["tick_count"] = int(state.get("tick_count", 0)) + 1
    state["events_processed"] = int(state.get("events_processed", 0)) + 1
    state["last_event_at"] = utc_now_iso()

    metrics: dict[str, Any] = dict(evt.get("metrics") or {})
    if not metrics and "metric_name" in evt and evt.get("value") is not None:
        metrics[str(evt["metric_name"])] = evt["value"]

    baselines: dict[str, list[float]] = dict(state.get("metric_baselines", {}))
    eval_res = _evaluate_telemetry(metrics, baselines)
    discovery_state = eval_res["discovery_state"]

    # Update rolling baselines only when reading is normal (prevents poisoning baseline with anomalies)
    if discovery_state == "normal":
        for m_name, raw_val in metrics.items():
            if isinstance(raw_val, (int, float)):
                hist = list(baselines.get(m_name, []))
                hist.append(float(raw_val))
                baselines[m_name] = hist[-20:]
        state["metric_baselines"] = baselines

    data_origin = evt.get("data_origin", "synthetic_live")
    entity_id = str(evt.get("entity_id", "dc-austin-1"))
    department: DepartmentDomain = evt.get("department", "infrastructure")
    detection_reason = "; ".join(eval_res["reasons"]) if eval_res["reasons"] else "Within normal baseline"

    stream_entry = {
        "event_id": evt.get("event_id", f"mon-{uuid4().hex[:8]}"),
        "idempotency_key": idem_key,
        "timestamp": utc_now_iso(),
        "data_origin": data_origin,
        "source": evt.get("source", data_origin),
        "synthetic": data_origin == "synthetic_live",
        "event_type": evt.get("event_type", "telemetry_sample"),
        "department": department,
        "entity_id": entity_id,
        "metrics": metrics,
        "discovery_state": discovery_state,
        "confidence": eval_res["confidence"],
        "detection_reason": detection_reason,
        "description": evt.get("description", detection_reason),
    }
    stream = list(state.get("event_stream", []))
    stream.insert(0, stream_entry)
    state["event_stream"] = stream[:30]

    # Persist live workload performance metrics onto the target Workload if applicable
    target_wl = store.get_doc(company_id, "workloads", entity_id)
    if target_wl:
        if "workload_completion_hours" in metrics:
            target_wl["workload_completion_hours"] = round(float(metrics["workload_completion_hours"]), 2)
        if "queue_latency_ms" in metrics:
            target_wl["queue_latency_ms"] = round(float(metrics["queue_latency_ms"]), 1)
        target_wl["measurement_timestamp"] = stream_entry["timestamp"]
        store.put_doc(company_id, "workloads", entity_id, target_wl)

    created_incident = None
    correlated_incident = None
    deduplicated = False

    if discovery_state != "normal":
        state["anomalies_detected"] = int(state.get("anomalies_detected", 0)) + 1

    # Only suspected_problem or confirmed_incident create/correlate incidents (single-metric mild anomaly does not)
    if discovery_state in ("suspected_problem", "confirmed_incident"):
        category, severity = _infer_category_and_severity(
            metrics, eval_res, str(evt.get("category", "operational"))
        )
        existing_incidents = store.list_collection(company_id, "incidents")
        duplicate = next(
            (
                i
                for i in existing_incidents
                if i.get("status") != "resolved"
                and entity_id in i.get("affected_entity_ids", [])
                and i.get("category") == category
            ),
            None,
        )

        if duplicate:
            deduplicated = True
            state["suppressed_duplicates"] = int(state.get("suppressed_duplicates", 0)) + 1
            ev_hist = list(duplicate.get("evidence_history", []))
            ev_hist.append(
                {
                    "event_id": stream_entry["event_id"],
                    "timestamp": stream_entry["timestamp"],
                    "reason": detection_reason,
                    "confidence": eval_res["confidence"],
                    "metrics": metrics,
                }
            )
            duplicate["evidence_history"] = ev_hist[-15:]
            duplicate["confidence"] = round(
                min(0.99, max(float(duplicate.get("confidence", 0.7)), eval_res["confidence"]) + 0.03),
                2,
            )
            if discovery_state == "confirmed_incident":
                duplicate["discovery_state"] = "confirmed_incident"
            store.put_doc(company_id, "incidents", duplicate["incident_id"], duplicate)
            correlated_incident = duplicate
        else:
            traversal = traverse_downstream(store, company_id, entity_id)
            affected_depts: list[DepartmentDomain] = [department]
            if traversal.get("found"):
                for d in traversal.get("affected_departments", []):
                    if d not in affected_depts:
                        affected_depts.append(d)

            inc_id = f"inc-auto-{uuid4().hex[:8]}"
            title_prefix = "[SYNTHETIC LIVE]" if data_origin == "synthetic_live" else "[EXTERNAL LIVE]"
            title = evt.get("title") or (
                f"{title_prefix} Autonomous Discovery on {entity_id}: "
                f"{'Cross-Metric Drift' if eval_res['cross_metric_flags'] else category.replace('_', ' ').title()}"
            )
            inc = Incident(
                incident_id=inc_id,
                company_id=company_id,
                title=title,
                category=category if category in ("power_disruption", "gpu_supply_delay", "security_exposure", "operational") else "operational",
                severity=severity,
                affected_entity_ids=[entity_id],
                affected_departments=affected_depts,
                independent_condition=category == "security_exposure",
                description=f"{evt.get('description', '')} | Detection: {detection_reason}".strip(" |"),
                status="open",
                provenance=ProvenanceMeta(
                    source_system=f"gosqr-discovery:{data_origin}",
                    source_ref=stream_entry["event_id"],
                    synthetic=data_origin == "synthetic_live",
                    reliability_score=eval_res["confidence"],
                ),
            ).model_dump()
            inc["origin"] = "auto_detected"
            inc["data_origin"] = data_origin
            inc["discovery_state"] = discovery_state
            inc["confidence"] = eval_res["confidence"]
            inc["detection_reason"] = detection_reason
            inc["evidence_history"] = [
                {
                    "event_id": stream_entry["event_id"],
                    "timestamp": stream_entry["timestamp"],
                    "reason": detection_reason,
                    "confidence": eval_res["confidence"],
                    "metrics": metrics,
                }
            ]
            store.put_doc(company_id, "incidents", inc_id, inc)
            created_incident = inc
            if discovery_state == "confirmed_incident":
                state["confirmed_incidents_count"] = int(state.get("confirmed_incidents_count", 0)) + 1

            store.append_audit_log(
                company_id,
                actor_uid,
                "system",
                "AUTONOMOUS_INCIDENT_DISCOVERED",
                "incident",
                inc_id,
                {
                    "discovery_state": discovery_state,
                    "confidence": eval_res["confidence"],
                    "reason": detection_reason,
                    "entity_id": entity_id,
                },
            )

    store.put_doc(company_id, "simulation_runs", "monitoring-state", state)
    return {
        "skipped": False,
        "idempotent_replay": False,
        "event": stream_entry,
        "discovery_state": discovery_state,
        "confidence": eval_res["confidence"],
        "detection_reason": detection_reason,
        "created_incident": created_incident,
        "correlated_incident": correlated_incident,
        "deduplicated": deduplicated,
        "monitoring": state,
    }
