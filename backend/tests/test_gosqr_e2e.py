"""End-to-end automated tests for GOSQR AI backend engines, RBAC, isolation, and flagship crisis."""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import unittest
from pathlib import Path

os.environ["GOSQR_EPHEMERAL_STORE"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException  # noqa: E402
from app.api.routes import (  # noqa: E402
    AiAuditRequest,
    CreateCompanyRequest,
    CreateProblemRequest,
    CrisisInjectionRequest,
    DecideApprovalRequest,
    ExecutePlanRequest,
    IngestionCommitRequest,
    IngestionPreviewRequest,
    MonitoringControlRequest,
    MonitoringIngestRequest,
    MonitoringModeRequest,
    ProvisionMembershipRequest,
    SubmitApprovalRequest,
    approval_decide,
    create_approval,
    create_company,
    create_problem,
    dependency_traverse,
    get_company_overview,
    ingestion_commit,
    ingestion_preview,
    investigate,
    monitoring_control,
    monitoring_ingest,
    monitoring_mode,
    monitoring_tick,
    plan_recovery,
    provision_membership,
    record_ai_audit,
    run_execution,
    trigger_crisis,
    verify_recovery,
)
from app.services.seed_nexus import NEXUS_COMPANY_ID, seed_nexus_technologies  # noqa: E402
from app.services.store import store  # noqa: E402


class TestGosqrPlatform(unittest.TestCase):
    def setUp(self) -> None:
        seed_nexus_technologies(store)

    def test_01_company_creation_and_tenant_isolation(self) -> None:
        res = create_company(
            CreateCompanyRequest(
                name="Acme Robotics",
                industry="Industrial Automation",
                size="400 employees",
                locations=["Detroit, US"],
                admin_name="Jordan Lee",
                admin_email="jordan@acme.example",
                departments=["finance", "infrastructure", "procurement"],
            ),
            x_actor_uid="user-acme-admin",
        )
        acme_id = res["company"]["company_id"]

        with self.assertRaises(HTTPException) as ctx:
            get_company_overview(
                NEXUS_COMPANY_ID,
                x_actor_uid="user-acme-admin",
                x_actor_company=acme_id,
                x_actor_role="company_admin",
            )
        self.assertEqual(ctx.exception.status_code, 403)

    def test_02_data_ingestion_csv_validation_and_duplicates(self) -> None:
        csv_data = (
            "record_id,category,monthly_budget_usd,actual_spend_usd,contingency_reserve_usd\n"
            "fin-new-01,Cloud Storage,50000,42000,10000\n"
            "fin-infra-ops,Duplicate Infra,1000,900,0\n"
            "fin-bad-row,,1000,900,0\n"
        )
        b64 = base64.b64encode(csv_data.encode("utf-8")).decode("ascii")
        pjson = ingestion_preview(
            NEXUS_COMPANY_ID,
            IngestionPreviewRequest(
                file_name="finance_import.csv",
                content_base64=b64,
                target_collection="finance_records",
            ),
            x_actor_uid="demo-admin",
            x_actor_company=None,
            x_actor_role="company_admin",
        )
        self.assertEqual(pjson["total_rows"], 3)
        self.assertEqual(pjson["valid_rows"], 1)
        self.assertEqual(pjson["duplicate_rows"], 1)
        self.assertEqual(pjson["error_rows"], 1)

        commit = ingestion_commit(
            NEXUS_COMPANY_ID,
            IngestionCommitRequest(
                file_name="finance_import.csv",
                file_format="csv",
                target_collection="finance_records",
                records=pjson["valid_records"],
                total_rows=pjson["total_rows"],
                duplicate_rows=pjson["duplicate_rows"],
                errors=pjson["errors"],
            ),
            x_actor_uid="demo-admin",
            x_actor_company=None,
            x_actor_role="company_admin",
        )
        self.assertEqual(commit["job"]["valid_rows"], 1)

    def test_03_dependency_traversal_uses_stored_edges(self) -> None:
        data = dependency_traverse(
            NEXUS_COMPANY_ID,
            "sup-apex-silicon",
            x_actor_uid="demo-admin",
            x_actor_company=None,
            x_actor_role="company_admin",
        )
        self.assertTrue(data["found"])
        self.assertIn("finance", data["affected_departments"])
        self.assertIn("customer_operations", data["affected_departments"])
        self.assertIn("research_development", data["affected_departments"])
        self.assertGreaterEqual(len(data["paths"]), 4)

    def test_04_flagship_crisis_investigation_approval_execution_verification(self) -> None:
        inj = trigger_crisis(
            NEXUS_COMPANY_ID,
            CrisisInjectionRequest(
                trigger_power_disruption=True,
                trigger_gpu_delay=True,
                trigger_security_misconfig=True,
                severity="high",
            ),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(len(inj["incidents"]), 3)
        self.assertEqual(inj["after_injection_metrics"]["misconfigured_policies"], 1)
        self.assertGreater(inj["after_injection_metrics"]["sla_penalty_exposure_usd"], 0)

        inv_json = investigate(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        self.assertEqual(len(inv_json["investigation"]["root_causes"]), 3)
        self.assertGreater(len(inv_json["impact_assessment"]["calculated_impacts"]), 0)
        self.assertGreater(len(inv_json["impact_assessment"]["hypothetical_scenarios"]), 0)

        plan = plan_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        self.assertEqual(len(plan["strategies"]), 3)

        apr_res = create_approval(
            NEXUS_COMPANY_ID,
            SubmitApprovalRequest(
                plan_id=plan["plan_id"],
                strategy_id=plan["recommended_strategy_id"],
                risk_tier="critical",
            ),
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        approval_id = apr_res["approval"]["approval_id"]

        with self.assertRaises(HTTPException) as ctx_premature:
            run_execution(
                NEXUS_COMPANY_ID,
                ExecutePlanRequest(approval_id=approval_id),
                x_actor_uid="demo-ops-director",
                x_actor_company=None,
                x_actor_role="operations_director",
            )
        self.assertEqual(ctx_premature.exception.status_code, 403)

        with self.assertRaises(HTTPException) as ctx_bad_role:
            approval_decide(
                NEXUS_COMPANY_ID,
                approval_id,
                DecideApprovalRequest(decision="approved", rationale="Self attempt"),
                x_actor_uid="demo-analyst",
                x_actor_company=None,
                x_actor_role="analyst",
            )
        self.assertEqual(ctx_bad_role.exception.status_code, 403)

        good_decide = approval_decide(
            NEXUS_COMPANY_ID,
            approval_id,
            DecideApprovalRequest(decision="approved", rationale="Approved failover and IAM lockdown."),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(good_decide["approval"]["status"], "approved")

        exec_res = run_execution(
            NEXUS_COMPANY_ID,
            ExecutePlanRequest(approval_id=approval_id),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(len(exec_res["executed_actions"]), 6)

        ver = verify_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )["verification"]
        self.assertEqual(ver["overall_status"], "verified_recovered")
        self.assertEqual(ver["after_metrics"]["misconfigured_policies"], 0)
        self.assertEqual(ver["after_metrics"]["active_unauthorized_access_exposures"], 0)
        self.assertEqual(ver["after_metrics"]["at_risk_slas"], 0)
        self.assertEqual(ver["after_metrics"]["sla_penalty_exposure_usd"], 0.0)

    def test_05_live_monitoring_and_auto_detection(self) -> None:
        paused = monitoring_control(
            NEXUS_COMPANY_ID,
            MonitoringControlRequest(command="pause"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(paused["monitoring"]["status"], "paused")

        skipped = monitoring_tick(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertTrue(skipped["skipped"])

        resumed = monitoring_control(
            NEXUS_COMPANY_ID,
            MonitoringControlRequest(command="resume"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(resumed["monitoring"]["status"], "active")

        # First 2 ticks are normal fluctuations (no false positives); 3rd tick discovers unfamiliar cross-metric drift.
        ticks = [
            monitoring_tick(
                NEXUS_COMPANY_ID,
                x_actor_uid="demo-ops-director",
                x_actor_company=None,
                x_actor_role="operations_director",
            )
            for _ in range(3)
        ]
        self.assertFalse(ticks[0]["skipped"])
        self.assertIsNone(ticks[0]["created_incident"])
        self.assertEqual(ticks[0]["discovery_state"], "normal")
        self.assertIsNotNone(ticks[2]["created_incident"])
        self.assertEqual(ticks[2]["created_incident"]["origin"], "auto_detected")

    def test_06_user_created_problem_dynamic_resolution_and_changes_requested(self) -> None:
        prob = create_problem(
            NEXUS_COMPANY_ID,
            CreateProblemRequest(
                title="Critical GPU Supplier Shipment Delay",
                description="Our critical GPU supplier has unexpectedly delayed a shipment for PO-2026-884.",
                department="procurement",
                severity="high",
            ),
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        self.assertEqual(prob["incident"]["origin"], "user_created")
        self.assertEqual(prob["incident"]["category"], "gpu_supply_delay")

        inv = investigate(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        self.assertGreaterEqual(len(inv["investigation"]["root_causes"]), 1)

        plan = plan_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        self.assertEqual(plan["recommended_strategy_id"], "strat-supply-expedite-rebalance")

        apr1 = create_approval(
            NEXUS_COMPANY_ID,
            SubmitApprovalRequest(
                plan_id=plan["plan_id"],
                strategy_id=plan["recommended_strategy_id"],
                risk_tier="high",
            ),
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )["approval"]["approval_id"]

        chg = approval_decide(
            NEXUS_COMPANY_ID,
            apr1,
            DecideApprovalRequest(decision="changes_requested", rationale="Verify freight cap."),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(chg["approval"]["status"], "changes_requested")

        apr2 = create_approval(
            NEXUS_COMPANY_ID,
            SubmitApprovalRequest(
                plan_id=plan["plan_id"],
                strategy_id=plan["recommended_strategy_id"],
                risk_tier="high",
            ),
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )["approval"]["approval_id"]
        approval_decide(
            NEXUS_COMPANY_ID,
            apr2,
            DecideApprovalRequest(decision="approved", rationale="Approved expedite."),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        exec_res = run_execution(
            NEXUS_COMPANY_ID,
            ExecutePlanRequest(approval_id=apr2, idempotency_key=f"idem-{apr2}"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(len(exec_res["executed_actions"]), 3)

        # Idempotent replay must not re-execute
        replay = run_execution(
            NEXUS_COMPANY_ID,
            ExecutePlanRequest(approval_id=apr2, idempotency_key=f"idem-{apr2}"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertTrue(replay.get("idempotent_replay"))

    def test_07_firebase_id_token_and_spoofed_role_rejection(self) -> None:
        # 1. Malformed Bearer token must be rejected with 401
        with self.assertRaises(HTTPException) as ctx_bad:
            get_company_overview(
                NEXUS_COMPANY_ID,
                authorization="Bearer invalid.token",
            )
        self.assertEqual(ctx_bad.exception.status_code, 401)

        # 2. Valid-structure Firebase token for demo-analyst must ignore spoofed x-actor-role: company_admin
        header_b64 = base64.urlsafe_b64encode(b'{"alg":"RS256"}').decode().rstrip("=")
        payload = json.dumps(
            {
                "aud": "grosqr-ai",
                "iss": "https://securetoken.google.com/grosqr-ai",
                "exp": int(time.time()) + 3600,
                "sub": "demo-analyst",
                "email": "analyst@nexus-synthetic.example",
            }
        ).encode()
        payload_b64 = base64.urlsafe_b64encode(payload).decode().rstrip("=")
        fake_sig = base64.urlsafe_b64encode(b"sig").decode().rstrip("=")
        token = f"{header_b64}.{payload_b64}.{fake_sig}"

        plan = plan_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        apr_id = create_approval(
            NEXUS_COMPANY_ID,
            SubmitApprovalRequest(
                plan_id=plan["plan_id"],
                strategy_id=plan["recommended_strategy_id"],
                risk_tier="high",
            ),
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )["approval"]["approval_id"]

        with self.assertRaises(HTTPException) as ctx_spoof:
            approval_decide(
                NEXUS_COMPANY_ID,
                apr_id,
                DecideApprovalRequest(decision="approved", rationale="Spoofed header"),
                x_actor_uid="demo-ops-director",
                x_actor_company=None,
                x_actor_role="company_admin",
                authorization=f"Bearer {token}",
            )
        self.assertEqual(ctx_spoof.exception.status_code, 403)

    def test_08_rbac_role_resolution_and_ops_director_approval_regression(self) -> None:
        def make_token(claims_dict: dict) -> str:
            h = base64.urlsafe_b64encode(b'{"alg":"RS256"}').decode().rstrip("=")
            p = base64.urlsafe_b64encode(json.dumps(claims_dict).encode()).decode().rstrip("=")
            s = base64.urlsafe_b64encode(b"sig").decode().rstrip("=")
            return f"{h}.{p}.{s}"

        # 1. Unmapped Firebase user on sample company defaults to least-privilege 'analyst'
        unmapped_token = make_token(
            {
                "aud": "grosqr-ai",
                "iss": "https://securetoken.google.com/grosqr-ai",
                "exp": int(time.time()) + 3600,
                "sub": "firebase-unmapped-uid",
                "email": "user@example.com",
            }
        )
        ov_unmapped = get_company_overview(
            NEXUS_COMPANY_ID,
            x_actor_uid="firebase-unmapped-uid",
            x_actor_company=None,
            x_actor_role="operations_director",  # spoofed frontend header ignored
            authorization=f"Bearer {unmapped_token}",
        )
        self.assertEqual(ov_unmapped["actor_role"], "analyst")

        # 2. Firebase user with verified companyRoles['nexus-tech'] == 'operations_director'
        ops_token = make_token(
            {
                "aud": "grosqr-ai",
                "iss": "https://securetoken.google.com/grosqr-ai",
                "exp": int(time.time()) + 3600,
                "sub": "firebase-ops-uid",
                "email": "ops@nexus-synthetic.example",
                "companyRoles": {NEXUS_COMPANY_ID: "operations_director"},
            }
        )
        ov_ops = get_company_overview(
            NEXUS_COMPANY_ID,
            x_actor_uid="firebase-ops-uid",
            x_actor_company=None,
            x_actor_role="analyst",
            authorization=f"Bearer {ops_token}",
        )
        self.assertEqual(ov_ops["actor_role"], "operations_director")

        plan = plan_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="firebase-unmapped-uid",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        apr_id = create_approval(
            NEXUS_COMPANY_ID,
            SubmitApprovalRequest(
                plan_id=plan["plan_id"],
                strategy_id=plan["recommended_strategy_id"],
                risk_tier="high",
            ),
            x_actor_uid="firebase-unmapped-uid",
            x_actor_company=None,
            x_actor_role="analyst",
        )["approval"]["approval_id"]

        # Unmapped analyst MUST be rejected (403)
        with self.assertRaises(HTTPException) as ctx_analyst:
            approval_decide(
                NEXUS_COMPANY_ID,
                apr_id,
                DecideApprovalRequest(decision="approved", rationale="Analyst attempt"),
                x_actor_uid="firebase-unmapped-uid",
                x_actor_company=None,
                x_actor_role="operations_director",
                authorization=f"Bearer {unmapped_token}",
            )
        self.assertEqual(ctx_analyst.exception.status_code, 403)

        # Authorized operations_director MUST succeed (200 -> approved)
        approved = approval_decide(
            NEXUS_COMPANY_ID,
            apr_id,
            DecideApprovalRequest(decision="approved", rationale="Authorized Ops Director sign-off"),
            x_actor_uid="firebase-ops-uid",
            x_actor_company=None,
            x_actor_role="analyst",
            authorization=f"Bearer {ops_token}",
        )
        self.assertEqual(approved["approval"]["status"], "approved")
        self.assertEqual(approved["approval"]["approver_role"], "operations_director")

    def test_09_sample_operator_provisioning_persistence_and_security(self) -> None:
        from app.services.demo_provisioning import provision_sample_operator
        from app.services.store import TenantStore
        import tempfile

        def make_token(uid: str) -> str:
            h = base64.urlsafe_b64encode(b'{"alg":"RS256"}').decode().rstrip("=")
            p = base64.urlsafe_b64encode(
                json.dumps(
                    {
                        "aud": "grosqr-ai",
                        "iss": "https://securetoken.google.com/grosqr-ai",
                        "exp": int(time.time()) + 3600,
                        "sub": uid,
                    }
                ).encode()
            ).decode().rstrip("=")
            s = base64.urlsafe_b64encode(b"sig").decode().rstrip("=")
            return f"{h}.{p}.{s}"

        # 1. Unauthorized analyst cannot self-provision elevated role (403)
        analyst_token = make_token("unauth-analyst-uid")
        with self.assertRaises(HTTPException) as ctx_prov:
            provision_membership(
                NEXUS_COMPANY_ID,
                ProvisionMembershipRequest(uid="unauth-analyst-uid", role="operations_director"),
                x_actor_uid="unauth-analyst-uid",
                x_actor_company=None,
                x_actor_role="company_admin",  # spoofed header ignored
                authorization=f"Bearer {analyst_token}",
            )
        self.assertEqual(ctx_prov.exception.status_code, 403)

        # 2. Server-side allowlisted demo operator UID resolves as operations_director & persists
        prev_env = os.environ.get("GOSQR_DEMO_OPERATOR_UIDS")
        os.environ["GOSQR_DEMO_OPERATOR_UIDS"] = "configured-demo-op-uid"
        try:
            op_token = make_token("configured-demo-op-uid")
            ov = get_company_overview(
                NEXUS_COMPANY_ID,
                x_actor_uid="configured-demo-op-uid",
                x_actor_company=None,
                x_actor_role="analyst",
                authorization=f"Bearer {op_token}",
            )
            self.assertEqual(ov["actor_role"], "operations_director")
            membership = store.get_doc(NEXUS_COMPANY_ID, "memberships", "configured-demo-op-uid")
            self.assertIsNotNone(membership)
            self.assertEqual(membership["role"], "operations_director")

            # 3. Persistence across store reload (simulated restart)
            with tempfile.TemporaryDirectory() as tmpdir:
                persist_file = Path(tmpdir) / "store.json"
                os.environ["GOSQR_EPHEMERAL_STORE"] = "0"
                s1 = TenantStore(data_file=persist_file)
                seed_nexus_technologies(s1)
                provision_sample_operator(s1, "persisted-op-uid", "operations_director")
                s2 = TenantStore(data_file=persist_file)
                reloaded = s2.get_doc(NEXUS_COMPANY_ID, "memberships", "persisted-op-uid")
                self.assertIsNotNone(reloaded)
                self.assertEqual(reloaded["role"], "operations_director")
                os.environ["GOSQR_EPHEMERAL_STORE"] = "1"
        finally:
            if prev_env is None:
                os.environ.pop("GOSQR_DEMO_OPERATOR_UIDS", None)
            else:
                os.environ["GOSQR_DEMO_OPERATOR_UIDS"] = prev_env

    def test_10_autonomous_unfamiliar_anomaly_correlation_idempotency_and_cursor(self) -> None:
        # 1. Normal metric fluctuation should not trigger false-positive incidents.
        normal_res = monitoring_ingest(
            NEXUS_COMPANY_ID,
            MonitoringIngestRequest(
                event_id="evt-normal-001",
                idempotency_key="idem-normal-001",
                data_origin="external_connected",
                department="infrastructure",
                entity_id="dc-1",
                event_type="telemetry_sample",
                metrics={
                    "dc1_available_power_mw": 11.9,
                    "gpu_utilization_pct": 74.5,
                    "workload_completion_hours": 4.2,
                    "queue_latency_ms": 18.0,
                },
                description="Routine DC-1 telemetry within nominal bounds.",
            ),
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        self.assertEqual(normal_res["discovery_state"], "normal")
        self.assertIsNone(normal_res["created_incident"])
        self.assertEqual(normal_res["event"]["data_origin"], "external_connected")

        # 2. Previously unseen cross-metric efficiency drift (GPU ~76% while latency/completion degrade).
        drift_res = monitoring_ingest(
            NEXUS_COMPANY_ID,
            MonitoringIngestRequest(
                event_id="evt-drift-002",
                idempotency_key="idem-drift-002",
                data_origin="synthetic_live",
                department="research_development",
                entity_id="gpu-cluster-b",
                event_type="cross_metric_telemetry",
                metrics={
                    "gpu_utilization_pct": 76.0,
                    "workload_completion_hours": 8.2,
                    "queue_latency_ms": 72.0,
                },
                description="Unfamiliar workload slowdown despite moderate GPU utilization.",
            ),
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        self.assertIn(drift_res["discovery_state"], {"suspected_problem", "confirmed_incident"})
        self.assertIsNotNone(drift_res["created_incident"])
        discovered_incident_id = drift_res["created_incident"]["incident_id"]
        self.assertGreater(len(drift_res["detection_reason"]), 0)

        # 3. Repeated equivalent anomaly correlates into existing incident & increments suppressed_duplicates.
        dup_res = monitoring_ingest(
            NEXUS_COMPANY_ID,
            MonitoringIngestRequest(
                event_id="evt-drift-003",
                idempotency_key="idem-drift-003",
                data_origin="synthetic_live",
                department="research_development",
                entity_id="gpu-cluster-b",
                event_type="cross_metric_telemetry",
                metrics={
                    "gpu_utilization_pct": 77.0,
                    "workload_completion_hours": 8.5,
                    "queue_latency_ms": 78.0,
                },
                description="Follow-up sample of the same cross-metric drift.",
            ),
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        self.assertIsNone(dup_res["created_incident"])
        self.assertTrue(dup_res["deduplicated"])
        self.assertEqual(dup_res["correlated_incident"]["incident_id"], discovered_incident_id)
        self.assertGreaterEqual(dup_res["monitoring"]["suppressed_duplicates"], 1)

        incident_doc = store.get_doc(NEXUS_COMPANY_ID, "incidents", discovered_incident_id)
        self.assertIsNotNone(incident_doc)
        self.assertGreaterEqual(len(incident_doc.get("evidence_history", [])), 2)

        # 4. Idempotent replay returns idempotent_replay=True without mutating counters.
        replay_res = monitoring_ingest(
            NEXUS_COMPANY_ID,
            MonitoringIngestRequest(
                event_id="evt-drift-003",
                idempotency_key="idem-drift-003",
                data_origin="synthetic_live",
                department="research_development",
                entity_id="gpu-cluster-b",
                event_type="cross_metric_telemetry",
                metrics={
                    "gpu_utilization_pct": 77.0,
                    "workload_completion_hours": 8.5,
                    "queue_latency_ms": 78.0,
                },
            ),
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        self.assertTrue(replay_res.get("idempotent_replay"))

        # 5. Threshold breach creates confirmed_incident.
        breach_res = monitoring_ingest(
            NEXUS_COMPANY_ID,
            MonitoringIngestRequest(
                event_id="evt-breach-004",
                idempotency_key="idem-breach-004",
                data_origin="user_uploaded",
                department="infrastructure",
                entity_id="dc-1",
                event_type="power_telemetry",
                metrics={"dc1_available_power_mw": 8.4, "pdu_temp_c": 43.2},
                description="Severe DC-1 power drop and PDU thermal breach.",
            ),
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        self.assertEqual(breach_res["discovery_state"], "confirmed_incident")
        self.assertIsNotNone(breach_res["created_incident"])

        # 6. Mode switching & synthetic live tick advance event_cursor.
        mode_res = monitoring_mode(
            NEXUS_COMPANY_ID,
            MonitoringModeRequest(mode="synthetic_live", interval_seconds=5),
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        self.assertEqual(mode_res["monitoring"]["mode"], "synthetic_live")
        cursor_before = mode_res["monitoring"]["event_cursor"]
        tick_res = monitoring_tick(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        self.assertGreater(tick_res["monitoring"]["event_cursor"], cursor_before)

        # 7. Dynamic investigation + recovery plan + RBAC + execution + verification for discovered incident.
        inv = investigate(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        self.assertGreaterEqual(len(inv["investigation"]["root_causes"]), 1)
        plan = plan_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        strategies = plan["strategies"]
        self.assertGreater(len(strategies), 0)
        first_action = strategies[0]["actions"][0]
        self.assertGreater(len(first_action.get("evidence_supporting", [])), 0)

        appr = create_approval(
            NEXUS_COMPANY_ID,
            SubmitApprovalRequest(
                plan_id=plan["plan_id"],
                strategy_id=plan["recommended_strategy_id"],
                risk_tier="medium",
            ),
            x_actor_uid="demo-analyst",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="analyst",
        )
        approval_id = appr["approval"]["approval_id"]
        with self.assertRaises(HTTPException) as ctx:
            approval_decide(
                NEXUS_COMPANY_ID,
                approval_id,
                DecideApprovalRequest(decision="approved", rationale="Analyst blocked"),
                x_actor_uid="demo-analyst",
                x_actor_company=NEXUS_COMPANY_ID,
                x_actor_role="analyst",
            )
        self.assertEqual(ctx.exception.status_code, 403)

        approval_decide(
            NEXUS_COMPANY_ID,
            approval_id,
            DecideApprovalRequest(decision="approved", rationale="Authorized director approval"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        exec_res = run_execution(
            NEXUS_COMPANY_ID,
            ExecutePlanRequest(approval_id=approval_id, idempotency_key=f"idem-{approval_id}"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertGreaterEqual(len(exec_res["executed_actions"]), 1)
        ver_res = verify_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertIn("verification", ver_res)
        # Verify before_state, after_state, and verification_result persisted on actions
        actions = store.list_collection(NEXUS_COMPANY_ID, "actions")
        self.assertGreater(len(actions), 0)
        self.assertIn("before_state", actions[0])
        self.assertIn("after_state", actions[0])
        self.assertNotEqual(actions[0].get("verification_result"), "pending_verification")

    def test_11_failed_action_execution_and_ai_audit_logging(self) -> None:
        # 1. Inject crisis, investigate, plan, and remove target DC-1 before execution to simulate target failure
        trigger_crisis(
            NEXUS_COMPANY_ID,
            CrisisInjectionRequest(
                trigger_power_disruption=True,
                trigger_gpu_delay=False,
                trigger_security_misconfig=False,
                severity="high",
            ),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        investigate(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        plan = plan_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        appr = create_approval(
            NEXUS_COMPANY_ID,
            SubmitApprovalRequest(
                plan_id=plan["plan_id"],
                strategy_id=plan["recommended_strategy_id"],
                risk_tier="high",
            ),
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        approval_id = appr["approval"]["approval_id"]
        approval_decide(
            NEXUS_COMPANY_ID,
            approval_id,
            DecideApprovalRequest(decision="approved", rationale="Approve for failure handling test"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        # Remove dc-austin-1 from tenant store so adjust_power_allocation fails cleanly
        store._ensure_tenant(NEXUS_COMPANY_ID)["datacenters"].pop("dc-austin-1", None)
        exec_res = run_execution(
            NEXUS_COMPANY_ID,
            ExecutePlanRequest(approval_id=approval_id, idempotency_key=f"idem-fail-{approval_id}"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertGreaterEqual(len(exec_res["failed_actions"]), 1)
        self.assertEqual(exec_res["failed_actions"][0]["status"], "failed")
        self.assertIn("not found", exec_res["failed_actions"][0]["execution_result"].lower())
        self.assertIn(exec_res["approval"]["status"], {"partially_failed", "failed"})

        ver_res = verify_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(ver_res["verification"]["overall_status"], "execution_failed")

        # 2. Verify AI inference provenance audit logging
        audit_res = record_ai_audit(
            NEXUS_COMPANY_ID,
            AiAuditRequest(
                task_type="cloud_investigation",
                requested_policy="cloud_first",
                selected_provider="cloud_gemini",
                sdk_inference_source="IN_CLOUD",
                model_name="gemini-2.5-flash",
                duration_ms=420,
            ),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(audit_res["audit_log"]["action"], "AI_INFERENCE_ROUTED")
        self.assertEqual(audit_res["audit_log"]["details"]["selected_provider"], "cloud_gemini")

    def test_12_workload_reallocation_metrics_and_incident_specific_verification(self) -> None:
        # 1. Ingest cross-metric drift on wl-rnd-foundation-v4 (8.19h, 74.3ms)
        ing = monitoring_ingest(
            NEXUS_COMPANY_ID,
            MonitoringIngestRequest(
                event_id="evt-wl-drift-819",
                idempotency_key="idem-wl-drift-819",
                data_origin="synthetic_live",
                department="research_development",
                entity_id="wl-rnd-foundation-v4",
                event_type="compute_telemetry_sample",
                metrics={
                    "gpu_utilization_pct": 76.9,
                    "workload_completion_hours": 8.19,
                    "queue_latency_ms": 74.3,
                },
                description="Workload completion 8.19h and queue latency 74.3ms.",
            ),
            x_actor_uid="demo-admin",
            x_actor_company=NEXUS_COMPANY_ID,
            x_actor_role="company_admin",
        )
        inc_id = ing["created_incident"]["incident_id"]

        investigate(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        plan = plan_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        appr = create_approval(
            NEXUS_COMPANY_ID,
            SubmitApprovalRequest(
                plan_id=plan["plan_id"],
                strategy_id=plan["recommended_strategy_id"],
                risk_tier="high",
            ),
            x_actor_uid="demo-analyst",
            x_actor_company=None,
            x_actor_role="analyst",
        )
        approval_id = appr["approval"]["approval_id"]
        approval_decide(
            NEXUS_COMPANY_ID,
            approval_id,
            DecideApprovalRequest(decision="approved", rationale="Approve DC-2 workload reallocation"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )

        exec_res = run_execution(
            NEXUS_COMPANY_ID,
            ExecutePlanRequest(approval_id=approval_id, idempotency_key=f"idem-wl-{approval_id}"),
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        realloc = next(
            (a for a in exec_res["executed_actions"] if a["action_type"] == "reallocate_gpu_workloads"),
            None,
        )
        self.assertIsNotNone(realloc)
        self.assertIn(inc_id, realloc["incident_ids"])
        self.assertEqual(realloc["before_state"]["datacenter_id"], "dc-austin-1")
        self.assertEqual(realloc["before_state"]["allocated_gpus"], 32)
        self.assertEqual(realloc["before_state"]["workload_completion_hours"], 8.19)
        self.assertEqual(realloc["before_state"]["queue_latency_ms"], 74.3)
        self.assertEqual(realloc["after_state"]["datacenter_id"], "dc-frankfurt-2")
        self.assertEqual(realloc["after_state"]["allocated_gpus"], 32)
        self.assertLess(realloc["after_state"]["workload_completion_hours"], 5.5)
        self.assertLess(realloc["after_state"]["queue_latency_ms"], 30.0)
        self.assertIn("measurement_timestamp", realloc["after_state"])

        ver_res = verify_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertEqual(ver_res["verification"]["overall_status"], "verified_recovered")
        check_names = [c["check"] for c in ver_res["verification"]["checks"]]
        self.assertTrue(any("wl-rnd-foundation-v4 Completion & Queue Latency Recovered" in n for n in check_names))

        # 2. Prove verification does NOT report verified_recovered if workload metrics remain degraded
        wl = store.get_doc(NEXUS_COMPANY_ID, "workloads", "wl-rnd-foundation-v4")
        wl["workload_completion_hours"] = 8.19
        wl["queue_latency_ms"] = 74.3
        store.put_doc(NEXUS_COMPANY_ID, "workloads", "wl-rnd-foundation-v4", wl)
        ver_degraded = verify_recovery(
            NEXUS_COMPANY_ID,
            x_actor_uid="demo-ops-director",
            x_actor_company=None,
            x_actor_role="operations_director",
        )
        self.assertNotEqual(ver_degraded["verification"]["overall_status"], "verified_recovered")

    def test_13_reliability_persistence_idempotency_atomic_failure_and_traceability(self) -> None:
        import tempfile
        from app.services.approval_execution_engine import (
            decide_approval,
            execute_approved_plan,
            submit_for_approval,
        )
        from app.services.intelligence_engine import generate_recovery_plan, run_investigation_and_impact
        from app.services.monitoring_engine import process_monitoring_event
        from app.services.simulation_engine import simulate_workload_reallocation
        from app.services.store import TenantStore
        from app.services.verification_engine import verify_simulation_recovery

        with tempfile.TemporaryDirectory() as tmpdir:
            persist_file = Path(tmpdir) / "reliability_store.json"
            prev_ephem = os.environ.get("GOSQR_EPHEMERAL_STORE")
            os.environ["GOSQR_EPHEMERAL_STORE"] = "0"
            try:
                s1 = TenantStore(data_file=persist_file)
                seed_nexus_technologies(s1)

                # 1. Isolated anomaly -> investigation -> plan -> approval -> execution -> verification
                ev = process_monitoring_event(
                    s1,
                    NEXUS_COMPANY_ID,
                    "demo-admin",
                    {
                        "event_id": "evt-rel-001",
                        "idempotency_key": "idem-rel-001",
                        "data_origin": "synthetic_live",
                        "department": "research_development",
                        "entity_id": "wl-rnd-foundation-v4",
                        "event_type": "compute_telemetry_sample",
                        "metrics": {
                            "gpu_utilization_pct": 76.9,
                            "workload_completion_hours": 8.19,
                            "queue_latency_ms": 74.3,
                        },
                    },
                )
                inc_id = ev["created_incident"]["incident_id"]
                run_investigation_and_impact(s1, NEXUS_COMPANY_ID, "demo-ops-director")
                plan = generate_recovery_plan(s1, NEXUS_COMPANY_ID, "demo-ops-director")
                appr = submit_for_approval(
                    s1, NEXUS_COMPANY_ID, plan["plan_id"], plan["recommended_strategy_id"], "demo-analyst", "high"
                )
                decide_approval(
                    s1, NEXUS_COMPANY_ID, appr["approval_id"], "demo-ops-director", "operations_director", "approved", "OK"
                )
                exec1 = execute_approved_plan(
                    s1, NEXUS_COMPANY_ID, appr["approval_id"], "demo-ops-director", "operations_director"
                )
                self.assertEqual(len(exec1["failed_actions"]), 0)
                ver1 = verify_simulation_recovery(s1, NEXUS_COMPANY_ID, "demo-ops-director")
                self.assertEqual(ver1["overall_status"], "verified_recovered")

                # 2. Idempotency: re-executing the same approval does NOT mutate GPUs again
                dc1_gpu_before = s1.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc1-h100")["available_units"]
                dc2_gpu_before = s1.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc2-h100")["available_units"]
                exec2 = execute_approved_plan(
                    s1, NEXUS_COMPANY_ID, appr["approval_id"], "demo-ops-director", "operations_director"
                )
                self.assertTrue(exec2.get("idempotent_replay"))
                self.assertEqual(
                    s1.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc1-h100")["available_units"],
                    dc1_gpu_before,
                )
                self.assertEqual(
                    s1.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc2-h100")["available_units"],
                    dc2_gpu_before,
                )

                # 3. Persistence across simulated backend restart (reload TenantStore from disk)
                s2 = TenantStore(data_file=persist_file)
                reloaded_wl = s2.get_doc(NEXUS_COMPANY_ID, "workloads", "wl-rnd-foundation-v4")
                self.assertEqual(reloaded_wl["datacenter_id"], "dc-frankfurt-2")
                self.assertLess(reloaded_wl["workload_completion_hours"], 5.5)
                self.assertLess(reloaded_wl["queue_latency_ms"], 30.0)
                reloaded_ver = s2.get_doc(NEXUS_COMPANY_ID, "verification_results", ver1["verification_id"])
                self.assertIsNotNone(reloaded_ver)
                self.assertIn(inc_id, reloaded_ver["incident_ids"])
                realloc_act = next(
                    a for a in s2.list_collection(NEXUS_COMPANY_ID, "actions")
                    if a["action_type"] == "reallocate_gpu_workloads"
                )
                self.assertIn(realloc_act["action_id"], reloaded_ver["action_ids"])
                self.assertIn(inc_id, realloc_act["incident_ids"])
                self.assertEqual(realloc_act["verification_result"], "verified_recovered")

                # 4. Atomic failure handling (missing workload, insufficient capacity, unhealthy destination)
                s_fail = TenantStore(data_file=Path(tmpdir) / "atomic_fail_store.json")
                seed_nexus_technologies(s_fail)
                src_before = dict(s_fail.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc1-h100"))
                dst_before = dict(s_fail.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc2-h100"))

                r_missing = simulate_workload_reallocation(s_fail, NEXUS_COMPANY_ID, "wl-missing", "dc-frankfurt-2")
                self.assertFalse(r_missing["ok"])

                # Insufficient destination GPU capacity (24 available < 32 required)
                r_cap = simulate_workload_reallocation(s_fail, NEXUS_COMPANY_ID, "wl-rnd-foundation-v4", "dc-frankfurt-2")
                self.assertFalse(r_cap["ok"])
                self.assertIn("insufficient gpu capacity", r_cap["error"].lower())
                self.assertEqual(
                    s_fail.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc1-h100")["allocated_units"],
                    src_before["allocated_units"],
                )
                self.assertEqual(
                    s_fail.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc2-h100")["allocated_units"],
                    dst_before["allocated_units"],
                )

                # Unhealthy destination datacenter
                dc2 = s_fail.get_doc(NEXUS_COMPANY_ID, "datacenters", "dc-frankfurt-2")
                dc2["status"] = "critical"
                s_fail.put_doc(NEXUS_COMPANY_ID, "datacenters", "dc-frankfurt-2", dc2)
                r_unhealthy = simulate_workload_reallocation(
                    s_fail, NEXUS_COMPANY_ID, "wl-rnd-foundation-v4", "dc-frankfurt-2"
                )
                self.assertFalse(r_unhealthy["ok"])
                self.assertIn("unhealthy", r_unhealthy["error"].lower())
                self.assertEqual(
                    s_fail.get_doc(NEXUS_COMPANY_ID, "gpu_inventory", "gpu-pool-dc1-h100")["allocated_units"],
                    src_before["allocated_units"],
                )
            finally:
                if prev_ephem is None:
                    os.environ.pop("GOSQR_EPHEMERAL_STORE", None)
                else:
                    os.environ["GOSQR_EPHEMERAL_STORE"] = prev_ephem


if __name__ == "__main__":
    unittest.main()
