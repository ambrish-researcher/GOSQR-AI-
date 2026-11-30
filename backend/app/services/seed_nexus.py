"""Deterministic synthetic dataset seeder for Nexus Technologies."""

from __future__ import annotations

from app.models.domain import (
    Company,
    Customer,
    DataSource,
    Datacenter,
    DepartmentConfig,
    DependencyEdge,
    FinanceRecord,
    GpuInventory,
    InfrastructureAsset,
    IntegrationConfig,
    Membership,
    ProvenanceMeta,
    PurchaseOrder,
    SecurityPolicy,
    ServiceCommitment,
    SimulationRun,
    Supplier,
    Workload,
)
from app.services.store import TenantStore

NEXUS_COMPANY_ID = "nexus-tech"


def seed_nexus_technologies(target_store: TenantStore) -> dict[str, str | int]:
    """Reset and seed Nexus Technologies with internally consistent synthetic enterprise data."""
    target_store.reset_company(NEXUS_COMPANY_ID)
    syn_prov = ProvenanceMeta(
        source_system="nexus-seed-generator",
        source_ref="deterministic-baseline-v1",
        synthetic=True,
        reliability_score=0.98,
    )

    company = Company(
        company_id=NEXUS_COMPANY_ID,
        name="Nexus Technologies",
        industry="Enterprise AI Cloud & Compute Systems",
        size="1,250 employees",
        locations=["Austin, TX (HQ & DC-1)", "Frankfurt, DE (DC-2)", "Bengaluru, IN (R&D)"],
        admin_name="Elena Vance",
        admin_email="elena.vance@nexus-synthetic.example",
        base_currency="USD",
        onboarding_completed=True,
        is_sample=True,
    )
    target_store.upsert_company(company.model_dump())

    # Default demo memberships (company_admin + viewer/analyst for testing RBAC)
    memberships = [
        Membership(
            uid="demo-admin",
            company_id=NEXUS_COMPANY_ID,
            role="company_admin",
            departments=[
                "finance",
                "infrastructure",
                "procurement",
                "research_development",
                "customer_operations",
                "security_compliance",
            ],
        ),
        Membership(
            uid="demo-ops-director",
            company_id=NEXUS_COMPANY_ID,
            role="operations_director",
            departments=["infrastructure", "customer_operations", "procurement"],
        ),
        Membership(
            uid="demo-analyst",
            company_id=NEXUS_COMPANY_ID,
            role="analyst",
            departments=["finance", "research_development"],
        ),
    ]
    for m in memberships:
        target_store.put_doc(NEXUS_COMPANY_ID, "memberships", m.uid, m.model_dump())

    # 10 enterprise departments (5 primary demo + 5 extended)
    departments = [
        DepartmentConfig(
            department_id="dept-finance",
            company_id=NEXUS_COMPANY_ID,
            domain="finance",
            name="Finance",
            is_primary_demo=True,
            lead_name="Marcus Chen",
            data_coverage_pct=100.0,
        ),
        DepartmentConfig(
            department_id="dept-infrastructure",
            company_id=NEXUS_COMPANY_ID,
            domain="infrastructure",
            name="Infrastructure",
            is_primary_demo=True,
            lead_name="Priya Nair",
            data_coverage_pct=100.0,
        ),
        DepartmentConfig(
            department_id="dept-procurement",
            company_id=NEXUS_COMPANY_ID,
            domain="procurement",
            name="Procurement",
            is_primary_demo=True,
            lead_name="David Alvarez",
            data_coverage_pct=100.0,
        ),
        DepartmentConfig(
            department_id="dept-rnd",
            company_id=NEXUS_COMPANY_ID,
            domain="research_development",
            name="AI Research",
            is_primary_demo=True,
            lead_name="Dr. Hannah Kim",
            data_coverage_pct=100.0,
        ),
        DepartmentConfig(
            department_id="dept-cust-ops",
            company_id=NEXUS_COMPANY_ID,
            domain="customer_operations",
            name="Customer Operations",
            is_primary_demo=True,
            lead_name="Samuel Okafor",
            data_coverage_pct=100.0,
        ),
        DepartmentConfig(
            department_id="dept-hr",
            company_id=NEXUS_COMPANY_ID,
            domain="hr",
            name="Human Resources",
            is_primary_demo=False,
            lead_name="Claire Dubois",
            data_coverage_pct=92.0,
        ),
        DepartmentConfig(
            department_id="dept-sales",
            company_id=NEXUS_COMPANY_ID,
            domain="sales",
            name="Sales",
            is_primary_demo=False,
            lead_name="Liam Brooks",
            data_coverage_pct=94.0,
        ),
        DepartmentConfig(
            department_id="dept-supply-chain",
            company_id=NEXUS_COMPANY_ID,
            domain="supply_chain",
            name="Supply Chain",
            is_primary_demo=False,
            lead_name="Kenji Sato",
            data_coverage_pct=96.0,
        ),
        DepartmentConfig(
            department_id="dept-it-ops",
            company_id=NEXUS_COMPANY_ID,
            domain="it_operations",
            name="Technology & IT Operations",
            is_primary_demo=False,
            lead_name="Nadia Patel",
            data_coverage_pct=95.0,
        ),
        DepartmentConfig(
            department_id="dept-security",
            company_id=NEXUS_COMPANY_ID,
            domain="security_compliance",
            name="Security & Compliance",
            is_primary_demo=False,
            lead_name="Vikram Rao",
            data_coverage_pct=100.0,
        ),
    ]
    for d in departments:
        target_store.put_doc(NEXUS_COMPANY_ID, "departments", d.department_id, d.model_dump())

    # Data sources & integrations
    sources = [
        DataSource(
            source_id="src-erp-fin",
            company_id=NEXUS_COMPANY_ID,
            name="NetSuite Synthetic Ledger",
            source_type="authorized_api",
            department="finance",
            provenance=syn_prov,
        ),
        DataSource(
            source_id="src-dc-telemetry",
            company_id=NEXUS_COMPANY_ID,
            name="DC-1 & DC-2 Power Telemetry",
            source_type="live_event",
            department="infrastructure",
            provenance=syn_prov,
        ),
        DataSource(
            source_id="src-gpu-scheduler",
            company_id=NEXUS_COMPANY_ID,
            name="Slurm / K8s GPU Cluster Feed",
            source_type="live_event",
            department="research_development",
            provenance=syn_prov,
        ),
        DataSource(
            source_id="src-scm-po",
            company_id=NEXUS_COMPANY_ID,
            name="Procurement PO Register",
            source_type="file_upload",
            department="procurement",
            provenance=syn_prov,
        ),
        DataSource(
            source_id="src-iam-audit",
            company_id=NEXUS_COMPANY_ID,
            name="Cloud IAM Access Stream",
            source_type="live_event",
            department="security_compliance",
            provenance=syn_prov,
        ),
    ]
    for s in sources:
        target_store.put_doc(NEXUS_COMPANY_ID, "data_sources", s.source_id, s.model_dump())

    integrations = [
        IntegrationConfig(
            integration_id="int-dcim",
            company_id=NEXUS_COMPANY_ID,
            provider="Schneider DCIM Telemetry (Simulated)",
            department="infrastructure",
            endpoint_hint="https://sim-dcim.nexus-synthetic.internal/v1/power",
        ),
        IntegrationConfig(
            integration_id="int-erp",
            company_id=NEXUS_COMPANY_ID,
            provider="Enterprise ERP Ledger (Simulated)",
            department="finance",
            endpoint_hint="https://sim-erp.nexus-synthetic.internal/v1/budgets",
        ),
        IntegrationConfig(
            integration_id="int-iam",
            company_id=NEXUS_COMPANY_ID,
            provider="Zero-Trust IAM Monitor (Simulated)",
            department="security_compliance",
            endpoint_hint="https://sim-iam.nexus-synthetic.internal/v1/policies",
        ),
    ]
    for integ in integrations:
        target_store.put_doc(NEXUS_COMPANY_ID, "integrations", integ.integration_id, integ.model_dump())

    # Datacenters
    datacenters = [
        Datacenter(
            datacenter_id="dc-austin-1",
            company_id=NEXUS_COMPANY_ID,
            name="Austin Core DC-1",
            region="us-central",
            total_power_mw=12.0,
            available_power_mw=12.0,
            used_power_mw=8.4,
            pue=1.22,
            status="nominal",
            provenance=syn_prov,
        ),
        Datacenter(
            datacenter_id="dc-frankfurt-2",
            company_id=NEXUS_COMPANY_ID,
            name="Frankfurt Edge DC-2",
            region="eu-central",
            total_power_mw=8.0,
            available_power_mw=8.0,
            used_power_mw=5.2,
            pue=1.25,
            status="nominal",
            provenance=syn_prov,
        ),
    ]
    for dc in datacenters:
        target_store.put_doc(NEXUS_COMPANY_ID, "datacenters", dc.datacenter_id, dc.model_dump())

    # Infrastructure Assets
    assets = [
        InfrastructureAsset(
            asset_id="asset-pdu-a1",
            company_id=NEXUS_COMPANY_ID,
            datacenter_id="dc-austin-1",
            name="Primary Substation PDU-A1",
            asset_type="pdu",
            capacity_units=12.0,
            utilized_units=8.4,
            provenance=syn_prov,
        ),
        InfrastructureAsset(
            asset_id="asset-cluster-hgx1",
            company_id=NEXUS_COMPANY_ID,
            datacenter_id="dc-austin-1",
            name="HGX H100 Compute Pod A",
            asset_type="compute_cluster",
            capacity_units=128.0,
            utilized_units=96.0,
            provenance=syn_prov,
        ),
        InfrastructureAsset(
            asset_id="asset-cluster-eu1",
            company_id=NEXUS_COMPANY_ID,
            datacenter_id="dc-frankfurt-2",
            name="EU Inference Pod B",
            asset_type="compute_cluster",
            capacity_units=64.0,
            utilized_units=40.0,
            provenance=syn_prov,
        ),
    ]
    for a in assets:
        target_store.put_doc(NEXUS_COMPANY_ID, "infrastructure_assets", a.asset_id, a.model_dump())

    # GPU Inventory (total 192 H100/A100 units across DC-1 & DC-2)
    gpus = [
        GpuInventory(
            gpu_id="gpu-pool-dc1-h100",
            company_id=NEXUS_COMPANY_ID,
            datacenter_id="dc-austin-1",
            model_name="NVIDIA H100 SXM (Synthetic Pool)",
            total_units=128,
            allocated_units=96,
            available_units=32,
            reserved_customer_units=64,
            offline_due_to_power=0,
            status="healthy",
            provenance=syn_prov,
        ),
        GpuInventory(
            gpu_id="gpu-pool-dc2-h100",
            company_id=NEXUS_COMPANY_ID,
            datacenter_id="dc-frankfurt-2",
            model_name="NVIDIA H100 PCIe (Synthetic Pool)",
            total_units=64,
            allocated_units=40,
            available_units=24,
            reserved_customer_units=32,
            offline_due_to_power=0,
            status="healthy",
            provenance=syn_prov,
        ),
    ]
    for g in gpus:
        target_store.put_doc(NEXUS_COMPANY_ID, "gpu_inventory", g.gpu_id, g.model_dump())

    # Suppliers & Purchase Orders
    suppliers = [
        Supplier(
            supplier_id="sup-apex-silicon",
            company_id=NEXUS_COMPANY_ID,
            name="Apex Silicon Systems",
            category="GPU Accelerator Hardware",
            on_time_rate_pct=94.5,
            lead_time_days=14,
            status="active",
            provenance=syn_prov,
        ),
        Supplier(
            supplier_id="sup-gridcore-power",
            company_id=NEXUS_COMPANY_ID,
            name="GridCore Industrial Power",
            category="Data Center Power & Cooling",
            on_time_rate_pct=98.0,
            lead_time_days=7,
            status="active",
            provenance=syn_prov,
        ),
    ]
    for sup in suppliers:
        target_store.put_doc(NEXUS_COMPANY_ID, "suppliers", sup.supplier_id, sup.model_dump())

    pos = [
        PurchaseOrder(
            po_id="po-gpu-2026-884",
            company_id=NEXUS_COMPANY_ID,
            supplier_id="sup-apex-silicon",
            item_description="32x H100 Expansion Node Batch #4",
            quantity=32,
            unit_cost_usd=28500.0,
            total_cost_usd=912000.0,
            expected_delivery_days=2,
            delay_days=0,
            target_datacenter_id="dc-austin-1",
            status="in_transit",
            provenance=syn_prov,
        ),
    ]
    for po in pos:
        target_store.put_doc(NEXUS_COMPANY_ID, "purchase_orders", po.po_id, po.model_dump())

    # Customers & Service Commitments
    customers = [
        Customer(
            customer_id="cust-meridian-bank",
            company_id=NEXUS_COMPANY_ID,
            name="Meridian Global Bank",
            tier="enterprise_platinum",
            annual_contract_value_usd=4800000.0,
            status="healthy",
            provenance=syn_prov,
        ),
        Customer(
            customer_id="cust-helix-health",
            company_id=NEXUS_COMPANY_ID,
            name="Helix BioHealth",
            tier="enterprise_gold",
            annual_contract_value_usd=2100000.0,
            status="healthy",
            provenance=syn_prov,
        ),
    ]
    for c in customers:
        target_store.put_doc(NEXUS_COMPANY_ID, "customers", c.customer_id, c.model_dump())

    # Workloads
    workloads = [
        Workload(
            workload_id="wl-meridian-fraud-inf",
            company_id=NEXUS_COMPANY_ID,
            department="customer_operations",
            name="Meridian Real-Time Fraud Inference",
            workload_type="customer_inference",
            priority="critical",
            required_gpus=48,
            allocated_gpus=48,
            datacenter_id="dc-austin-1",
            deadline_hours=24.0,
            progress_pct=100.0,
            status="running",
            customer_id="cust-meridian-bank",
            provenance=syn_prov,
        ),
        Workload(
            workload_id="wl-helix-diagnostics-inf",
            company_id=NEXUS_COMPANY_ID,
            department="customer_operations",
            name="Helix Clinical Triage Inference",
            workload_type="customer_inference",
            priority="critical",
            required_gpus=16,
            allocated_gpus=16,
            datacenter_id="dc-austin-1",
            deadline_hours=24.0,
            progress_pct=100.0,
            status="running",
            customer_id="cust-helix-health",
            provenance=syn_prov,
        ),
        Workload(
            workload_id="wl-rnd-foundation-v4",
            company_id=NEXUS_COMPANY_ID,
            department="research_development",
            name="Nexus-Core v4 Foundation Model Training",
            workload_type="ai_training",
            priority="high",
            required_gpus=32,
            allocated_gpus=32,
            datacenter_id="dc-austin-1",
            deadline_hours=36.0,
            progress_pct=68.0,
            status="running",
            customer_id="cust-meridian-bank",
            provenance=syn_prov,
        ),
        Workload(
            workload_id="wl-rnd-experimental-ablation",
            company_id=NEXUS_COMPANY_ID,
            department="research_development",
            name="Non-Critical Vision Ablation Sweep",
            workload_type="ai_training",
            priority="low",
            required_gpus=24,
            allocated_gpus=24,
            datacenter_id="dc-frankfurt-2",
            deadline_hours=120.0,
            progress_pct=35.0,
            status="running",
            provenance=syn_prov,
        ),
        Workload(
            workload_id="wl-eu-customer-portal",
            company_id=NEXUS_COMPANY_ID,
            department="customer_operations",
            name="EU Enterprise Copilot Inference",
            workload_type="customer_inference",
            priority="high",
            required_gpus=16,
            allocated_gpus=16,
            datacenter_id="dc-frankfurt-2",
            deadline_hours=24.0,
            progress_pct=100.0,
            status="running",
            customer_id="cust-helix-health",
            provenance=syn_prov,
        ),
    ]
    for w in workloads:
        target_store.put_doc(NEXUS_COMPANY_ID, "workloads", w.workload_id, w.model_dump())

    slas = [
        ServiceCommitment(
            sla_id="sla-meridian-01",
            company_id=NEXUS_COMPANY_ID,
            customer_id="cust-meridian-bank",
            workload_id="wl-meridian-fraud-inf",
            uptime_target_pct=99.95,
            current_projected_uptime_pct=99.98,
            max_latency_ms=45.0,
            penalty_per_hour_usd=18500.0,
            status="met",
            provenance=syn_prov,
        ),
        ServiceCommitment(
            sla_id="sla-helix-02",
            company_id=NEXUS_COMPANY_ID,
            customer_id="cust-helix-health",
            workload_id="wl-helix-diagnostics-inf",
            uptime_target_pct=99.90,
            current_projected_uptime_pct=99.95,
            max_latency_ms=65.0,
            penalty_per_hour_usd=9500.0,
            status="met",
            provenance=syn_prov,
        ),
    ]
    for sla in slas:
        target_store.put_doc(NEXUS_COMPANY_ID, "service_commitments", sla.sla_id, sla.model_dump())

    # Finance records
    finance_records = [
        FinanceRecord(
            record_id="fin-infra-ops",
            company_id=NEXUS_COMPANY_ID,
            category="Infrastructure & Power Operations",
            monthly_budget_usd=650000.0,
            actual_spend_usd=540000.0,
            contingency_reserve_usd=420000.0,
            sla_penalty_exposure_usd=0.0,
            hourly_downtime_cost_usd=28000.0,
            provenance=syn_prov,
        ),
        FinanceRecord(
            record_id="fin-gpu-capex",
            company_id=NEXUS_COMPANY_ID,
            category="GPU Procurement & Compute Expansion",
            monthly_budget_usd=1200000.0,
            actual_spend_usd=912000.0,
            contingency_reserve_usd=300000.0,
            sla_penalty_exposure_usd=0.0,
            hourly_downtime_cost_usd=12000.0,
            provenance=syn_prov,
        ),
    ]
    for f in finance_records:
        target_store.put_doc(NEXUS_COMPANY_ID, "finance_records", f.record_id, f.model_dump())

    # Security Policies
    policies = [
        SecurityPolicy(
            policy_id="pol-migration-svc",
            company_id=NEXUS_COMPANY_ID,
            principal_name="svc-workload-migrator@nexus-synthetic.iam",
            principal_type="service_account",
            allowed_scopes=["compute.workloads.read", "compute.scheduler.write"],
            least_privilege_compliant=True,
            misconfigured=False,
            risk_level="low",
            provenance=syn_prov,
        ),
        SecurityPolicy(
            policy_id="pol-telemetry-ingest",
            company_id=NEXUS_COMPANY_ID,
            principal_name="svc-telemetry-collector@nexus-synthetic.iam",
            principal_type="service_account",
            allowed_scopes=["telemetry.metrics.write"],
            least_privilege_compliant=True,
            misconfigured=False,
            risk_level="low",
            provenance=syn_prov,
        ),
    ]
    for p in policies:
        target_store.put_doc(NEXUS_COMPANY_ID, "security_policies", p.policy_id, p.model_dump())

    # Canonical Enterprise Dependency Chain (Graph)
    edges = [
        DependencyEdge(
            edge_id="edge-01",
            company_id=NEXUS_COMPANY_ID,
            source_id="sup-apex-silicon",
            source_type="supplier",
            source_label="Apex Silicon Systems",
            source_department="procurement",
            relation="fulfills",
            target_id="po-gpu-2026-884",
            target_type="purchase_order",
            target_label="PO-2026-884 (32x H100)",
            target_department="procurement",
            criticality="high",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-02",
            company_id=NEXUS_COMPANY_ID,
            source_id="po-gpu-2026-884",
            source_type="purchase_order",
            source_label="PO-2026-884 (32x H100)",
            source_department="procurement",
            relation="supplies_compute_to",
            target_id="gpu-pool-dc1-h100",
            target_type="gpu_inventory",
            target_label="DC-1 H100 GPU Pool",
            target_department="infrastructure",
            criticality="high",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-03",
            company_id=NEXUS_COMPANY_ID,
            source_id="dc-austin-1",
            source_type="datacenter",
            source_label="Austin Core DC-1 (12 MW)",
            source_department="infrastructure",
            relation="powers",
            target_id="gpu-pool-dc1-h100",
            target_type="gpu_inventory",
            target_label="DC-1 H100 GPU Pool",
            target_department="infrastructure",
            criticality="critical",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-04",
            company_id=NEXUS_COMPANY_ID,
            source_id="gpu-pool-dc1-h100",
            source_type="gpu_inventory",
            source_label="DC-1 H100 GPU Pool",
            source_department="infrastructure",
            relation="hosts",
            target_id="wl-meridian-fraud-inf",
            target_type="workload",
            target_label="Meridian Fraud Inference",
            target_department="customer_operations",
            criticality="critical",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-05",
            company_id=NEXUS_COMPANY_ID,
            source_id="gpu-pool-dc1-h100",
            source_type="gpu_inventory",
            source_label="DC-1 H100 GPU Pool",
            source_department="infrastructure",
            relation="hosts",
            target_id="wl-rnd-foundation-v4",
            target_type="workload",
            target_label="Nexus-Core v4 Training",
            target_department="research_development",
            criticality="high",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-06",
            company_id=NEXUS_COMPANY_ID,
            source_id="gpu-pool-dc1-h100",
            source_type="gpu_inventory",
            source_label="DC-1 H100 GPU Pool",
            source_department="infrastructure",
            relation="hosts",
            target_id="wl-helix-diagnostics-inf",
            target_type="workload",
            target_label="Helix Clinical Triage",
            target_department="customer_operations",
            criticality="critical",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-07",
            company_id=NEXUS_COMPANY_ID,
            source_id="wl-meridian-fraud-inf",
            source_type="workload",
            source_label="Meridian Fraud Inference",
            source_department="customer_operations",
            relation="governs_sla",
            target_id="sla-meridian-01",
            target_type="service_commitment",
            target_label="Meridian SLA (99.95%)",
            target_department="customer_operations",
            criticality="critical",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-08",
            company_id=NEXUS_COMPANY_ID,
            source_id="wl-rnd-foundation-v4",
            source_type="workload",
            source_label="Nexus-Core v4 Training",
            source_department="research_development",
            relation="impacts_delivery_for",
            target_id="cust-meridian-bank",
            target_type="customer",
            target_label="Meridian Global Bank ($4.8M)",
            target_department="customer_operations",
            criticality="high",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-09",
            company_id=NEXUS_COMPANY_ID,
            source_id="sla-meridian-01",
            source_type="service_commitment",
            source_label="Meridian SLA (99.95%)",
            source_department="customer_operations",
            relation="exposes_financial_risk",
            target_id="fin-infra-ops",
            target_type="finance_record",
            target_label="Finance Penalty & Burn Ledger",
            target_department="finance",
            criticality="critical",
            provenance=syn_prov,
        ),
        DependencyEdge(
            edge_id="edge-10",
            company_id=NEXUS_COMPANY_ID,
            source_id="dc-frankfurt-2",
            source_type="datacenter",
            source_label="Frankfurt Edge DC-2 (8 MW)",
            source_department="infrastructure",
            relation="powers",
            target_id="gpu-pool-dc2-h100",
            target_type="gpu_inventory",
            target_label="DC-2 H100 GPU Pool",
            target_department="infrastructure",
            criticality="high",
            provenance=syn_prov,
        ),
    ]
    for e in edges:
        target_store.put_doc(NEXUS_COMPANY_ID, "dependencies", e.edge_id, e.model_dump())

    # Initial clean SimulationRun
    sim_run = SimulationRun(
        run_id="sim-active",
        company_id=NEXUS_COMPANY_ID,
        status="idle",
        severity="high",
        injected_conditions=[],
        before_snapshot={
            "dc1_available_power_mw": 12.0,
            "dc1_gpu_available": 32,
            "dc1_gpu_total": 128,
            "dc2_gpu_available": 24,
            "total_available_gpus": 56,
            "misconfigured_policies": 0,
            "unauthorized_access_attempts": 0,
            "sla_penalty_exposure_usd": 0.0,
        },
    )
    target_store.put_doc(NEXUS_COMPANY_ID, "simulation_runs", sim_run.run_id, sim_run.model_dump())

    target_store.append_audit_log(
        company_id=NEXUS_COMPANY_ID,
        actor_uid="system-seeder",
        actor_role="system",
        action="NEXUS_BASELINE_SEEDED",
        resource_type="company",
        resource_id=NEXUS_COMPANY_ID,
        details={"synthetic": True, "departments": len(departments), "edges": len(edges)},
    )

    from app.services.demo_provisioning import sync_configured_demo_operators
    sync_configured_demo_operators(target_store)

    return {
        "company_id": NEXUS_COMPANY_ID,
        "departments": len(departments),
        "dependencies": len(edges),
        "workloads": len(workloads),
    }
