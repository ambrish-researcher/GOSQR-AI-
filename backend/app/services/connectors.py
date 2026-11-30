"""Extensible Enterprise Telemetry Connectors (Synthetic Live & External Integration Contracts)."""

from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod
from typing import Any, Literal

from app.models.domain import DepartmentDomain, utc_now_iso

DataOrigin = Literal["synthetic_live", "user_uploaded", "external_connected"]


class EnterpriseConnector(ABC):
    """Base contract for enterprise telemetry and event connectors."""

    connector_id: str
    name: str
    domain: DepartmentDomain
    data_origin: DataOrigin
    auth_boundary: str

    @abstractmethod
    def status_summary(self) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def fetch_next_telemetry(self, cursor: int, seed: int = 42) -> dict[str, Any]:
        raise NotImplementedError


class SyntheticNexusConnector(EnterpriseConnector):
    """
    Continuously evolving, seeded-reproducible telemetry generator for Nexus Technologies.
    Produces normal baseline fluctuations AND unfamiliar correlated multi-metric anomalies
    without relying on hardcoded incident templates.
    """

    connector_id = "conn-nexus-synthetic-live"
    name = "Nexus Synthetic Live Telemetry Stream"
    domain: DepartmentDomain = "infrastructure"
    data_origin: DataOrigin = "synthetic_live"
    auth_boundary = "Internal Simulator Sandbox (No external credentials)"

    def status_summary(self) -> dict[str, Any]:
        return {
            "connector_id": self.connector_id,
            "name": self.name,
            "domain": self.domain,
            "data_origin": self.data_origin,
            "status": "active",
            "auth_boundary": self.auth_boundary,
        }

    def fetch_next_telemetry(self, cursor: int, seed: int = 42) -> dict[str, Any]:
        rng = random.Random(seed + cursor * 7919)
        phase = cursor % 7

        # Baseline normal fluctuations (phases 0, 1, 3, 5)
        if phase in (0, 1, 3, 5):
            dc1_power = round(11.6 + rng.uniform(-0.25, 0.25), 2)
            gpu_util = round(74.0 + rng.uniform(-3.0, 3.0), 1)
            completion_hrs = round(4.2 + rng.uniform(-0.2, 0.2), 2)
            queue_ms = round(18.0 + rng.uniform(-2.0, 2.0), 1)
            return {
                "event_id": f"syn-cur-{cursor}",
                "idempotency_key": f"syn-cursor-{cursor}",
                "cursor": cursor,
                "timestamp": utc_now_iso(),
                "data_origin": "synthetic_live",
                "department": "infrastructure" if phase in (0, 3) else "research_development",
                "entity_id": "dc-austin-1" if phase in (0, 3) else "wl-rnd-foundation-v4",
                "event_type": "telemetry_sample",
                "metrics": {
                    "dc1_available_power_mw": dc1_power,
                    "gpu_utilization_pct": gpu_util,
                    "workload_completion_hours": completion_hrs,
                    "queue_latency_ms": queue_ms,
                },
                "description": (
                    f"Routine telemetry sample #{cursor}: DC-1 power {dc1_power} MW, "
                    f"GPU util {gpu_util}%, completion {completion_hrs}h, queue {queue_ms}ms."
                ),
            }

        # Phase 2: Unfamiliar Cross-Metric Compute Efficiency Drift
        # GPU utilization looks completely normal (~76%), while completion time, queue latency, and power drift!
        if phase == 2:
            gpu_util = round(76.2 + rng.uniform(-1.0, 1.0), 1)
            completion_hrs = round(7.9 + rng.uniform(0.1, 0.5), 2)
            queue_ms = round(68.0 + rng.uniform(2.0, 8.0), 1)
            return {
                "event_id": f"syn-cur-{cursor}",
                "idempotency_key": f"syn-cursor-{cursor}",
                "cursor": cursor,
                "timestamp": utc_now_iso(),
                "data_origin": "synthetic_live",
                "department": "research_development",
                "entity_id": "wl-rnd-foundation-v4",
                "event_type": "compute_telemetry_sample",
                "metrics": {
                    "gpu_utilization_pct": gpu_util,
                    "workload_completion_hours": completion_hrs,
                    "queue_latency_ms": queue_ms,
                },
                "description": (
                    f"Telemetry #{cursor}: GPU util nominal ({gpu_util}%), but workload completion "
                    f"climbed to {completion_hrs}h and queue latency spiked to {queue_ms}ms."
                ),
            }

        # Phase 4: Customer Inference Tail-Latency & Finance Burn Velocity Drift
        if phase == 4:
            latency_ms = round(61.5 + rng.uniform(1.0, 6.0), 1)
            burn_rate_usd = round(31500.0 + rng.uniform(500.0, 2000.0), 2)
            return {
                "event_id": f"syn-cur-{cursor}",
                "idempotency_key": f"syn-cursor-{cursor}",
                "cursor": cursor,
                "timestamp": utc_now_iso(),
                "data_origin": "synthetic_live",
                "department": "customer_operations",
                "entity_id": "sla-meridian-01",
                "event_type": "sla_latency_telemetry",
                "metrics": {
                    "inference_p99_latency_ms": latency_ms,
                    "hourly_burn_usd": burn_rate_usd,
                },
                "description": (
                    f"Telemetry #{cursor}: Meridian inference p99 latency reached {latency_ms}ms "
                    f"(target <= 45ms) with hourly burn ${burn_rate_usd:,.0f}."
                ),
            }

        # Phase 6: Gradual DC-1 Power Headroom & Thermal Drift
        dc1_power = round(8.6 - 0.15 * math.sin(cursor), 2)
        return {
            "event_id": f"syn-cur-{cursor}",
            "idempotency_key": f"syn-cursor-{cursor}",
            "cursor": cursor,
            "timestamp": utc_now_iso(),
            "data_origin": "synthetic_live",
            "department": "infrastructure",
            "entity_id": "dc-austin-1",
            "event_type": "power_telemetry_sample",
            "metrics": {
                "dc1_available_power_mw": dc1_power,
                "pdu_temp_c": round(41.8 + rng.uniform(0.2, 1.4), 1),
            },
            "description": (
                f"Telemetry #{cursor}: DC-1 available power drifted to {dc1_power} MW (baseline 12.0 MW)."
            ),
        }


class ExternalConnectorStub(EnterpriseConnector):
    """Architectural contract for external authorised enterprise connectors (not live until configured)."""

    def __init__(
        self,
        connector_id: str,
        name: str,
        domain: DepartmentDomain,
        auth_boundary: str,
    ) -> None:
        self.connector_id = connector_id
        self.name = name
        self.domain = domain
        self.data_origin: DataOrigin = "external_connected"
        self.auth_boundary = auth_boundary

    def status_summary(self) -> dict[str, Any]:
        return {
            "connector_id": self.connector_id,
            "name": self.name,
            "domain": self.domain,
            "data_origin": self.data_origin,
            "status": "not_configured",
            "auth_boundary": self.auth_boundary,
            "retry_policy": "exponential_backoff_max_3",
        }

    def fetch_next_telemetry(self, cursor: int, seed: int = 42) -> dict[str, Any]:
        raise RuntimeError(
            f"External connector '{self.connector_id}' is not configured with live credentials."
        )


EXTERNAL_CONNECTOR_CATALOG: list[EnterpriseConnector] = [
    ExternalConnectorStub(
        "ext-infra-dcim",
        "Infrastructure DCIM & Power API",
        "infrastructure",
        "OAuth2 Client Credentials + mTLS",
    ),
    ExternalConnectorStub(
        "ext-cloud-metrics",
        "Cloud Monitoring & GPU Cluster Metrics",
        "research_development",
        "IAM Workload Identity Federation",
    ),
    ExternalConnectorStub(
        "ext-erp-finance",
        "Finance / ERP Ledger Connector",
        "finance",
        "Read-Only OAuth2 + Field Redaction",
    ),
    ExternalConnectorStub(
        "ext-procurement-scm",
        "Procurement & Supplier Webhook",
        "procurement",
        "HMAC-SHA256 Signed Webhook",
    ),
    ExternalConnectorStub(
        "ext-customer-sla",
        "Customer Operations & SLA Stream",
        "customer_operations",
        "Scoped Bearer API Token",
    ),
    ExternalConnectorStub(
        "ext-security-iam",
        "Security & IAM Audit Stream",
        "security_compliance",
        "SIEM Pull Connector (Least Privilege)",
    ),
]


def get_connector_inventory() -> list[dict[str, Any]]:
    synthetic = SyntheticNexusConnector().status_summary()
    return [synthetic, *[c.status_summary() for c in EXTERNAL_CONNECTOR_CATALOG]]
