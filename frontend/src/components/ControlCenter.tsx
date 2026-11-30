"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Bell,
  Cloud,
  Cpu,
  Menu,
  Pause,
  Play,
  PlusCircle,
  Radio,
  RotateCcw,
  Search,
  Settings,
  X,
} from "lucide-react";
import { apiFetch, type ActorHeaders } from "@/lib/api";
import { getAppCheckStatus } from "@/lib/firebase";
import { syncCompanyToFirestore } from "@/lib/firestore-sync";
import {
  routeHybridIncidentIntake,
  runCloudInvestigationWithFirebaseAI,
  type CloudInvestigationBrief,
  type HybridIntakeResponse,
  type SelectedAIProvider,
} from "@/lib/hybrid-ai";
import { DataIntegrationPanel } from "./DataIntegrationPanel";
import { EnterpriseGraph, type GraphEdge, type GraphNode } from "./EnterpriseGraph";
import { HybridDiagnosticsPanel } from "./HybridDiagnosticsPanel";
import { NeuralEnterpriseGlobe } from "./NeuralEnterpriseGlobe";

type ScreenId =
  | "overview"
  | "graph"
  | "monitoring"
  | "problems"
  | "new_problem"
  | "data"
  | "investigation"
  | "resolution"
  | "approvals"
  | "execution"
  | "verification"
  | "diagnostics"
  | "departments"
  | "logs"
  | "settings";

const TOP_NAV: { id: ScreenId; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "graph", label: "Graph" },
  { id: "monitoring", label: "Monitoring" },
  { id: "problems", label: "Problems" },
  { id: "new_problem", label: "New Problem" },
  { id: "data", label: "Data" },
  { id: "investigation", label: "Investigation" },
  { id: "resolution", label: "Resolution" },
  { id: "approvals", label: "Approvals" },
  { id: "execution", label: "Execution" },
  { id: "verification", label: "Verification" },
  { id: "diagnostics", label: "Diagnostics" },
  { id: "departments", label: "Departments" },
  { id: "logs", label: "Logs" },
  { id: "settings", label: "Settings" },
];

interface OverviewData {
  actor_uid?: string;
  actor_role?: string;
  company: {
    company_id: string;
    name: string;
    industry: string;
    size: string;
    locations: string[];
    admin_name: string;
    is_sample: boolean;
  };
  departments: Array<{
    department_id: string;
    domain: string;
    name: string;
    lead_name: string;
    integration_status: string;
    data_coverage_pct: number;
    is_primary_demo: boolean;
  }>;
  metrics: {
    dc1_available_power_mw: number;
    dc1_total_power_mw: number;
    total_available_gpus: number;
    offline_gpus_due_to_power: number;
    throttled_or_paused_workloads: number;
    delayed_purchase_orders: number;
    misconfigured_policies: number;
    active_unauthorized_access_exposures: number;
    at_risk_slas: number;
    sla_penalty_exposure_usd: number;
  };
  open_incidents: number;
  incidents: Array<{
    incident_id: string;
    title: string;
    category: string;
    severity: string;
    description: string;
    status: string;
    origin?: string;
    detected_at?: string;
    independent_condition: boolean;
    affected_entity_ids?: string[];
    affected_departments: string[];
  }>;
  simulation: {
    status: string;
    severity: string;
    injected_conditions: string[];
  } | null;
  approvals: Array<{
    approval_id: string;
    plan_id: string;
    strategy_id: string;
    risk_tier: string;
    status: string;
    requested_by_uid: string;
    approver_uid?: string;
    approver_role?: string;
    rationale?: string;
  }>;
  verifications: Array<{
    verification_id: string;
    overall_status: string;
    before_metrics: Record<string, number>;
    after_metrics: Record<string, number>;
    actions_completed: string[];
    actions_failed: string[];
    remaining_risks: string[];
    unresolved_issues: string[];
    checks: Array<{ check: string; passed: boolean; observed: string }>;
  }>;
}

interface MonitoringState {
  mode?: "synthetic_live" | "external_integration";
  status: string;
  interval_seconds?: number;
  event_cursor?: number;
  tick_count: number;
  events_processed: number;
  anomalies_detected?: number;
  confirmed_incidents_count?: number;
  suppressed_duplicates?: number;
  last_event_at: string;
  connectors?: Array<{
    connector_id: string;
    name: string;
    domain: string;
    data_origin: string;
    status: string;
    auth_boundary: string;
  }>;
  event_stream: Array<{
    event_id: string;
    timestamp: string;
    data_origin?: string;
    source: string;
    synthetic: boolean;
    event_type: string;
    department: string;
    entity_id: string;
    metric_name?: string;
    value?: unknown;
    threshold?: unknown;
    discovery_state?: string;
    confidence?: number;
    detection_reason?: string;
    description: string;
  }>;
}

export function ControlCenter({
  companyId,
  actor,
  isAuthenticated,
  onActorRoleChange,
  onSwitchWorkspace,
}: {
  companyId: string;
  actor: ActorHeaders;
  isAuthenticated?: boolean;
  onActorRoleChange: (role: string) => void;
  onSwitchWorkspace: () => void;
}) {
  const [screen, setScreen] = useState<ScreenId>("overview");
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [monitoring, setMonitoring] = useState<MonitoringState | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [globalSearch, setGlobalSearch] = useState("");
  const [showNotifications, setShowNotifications] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [autoStream, setAutoStream] = useState(false);
  const [firestoreStatus, setFirestoreStatus] = useState("Ready");

  // Domain collections
  const [datacenters, setDatacenters] = useState<Record<string, unknown>[]>([]);
  const [gpus, setGpus] = useState<Record<string, unknown>[]>([]);
  const [workloads, setWorkloads] = useState<Record<string, unknown>[]>([]);
  const [finance, setFinance] = useState<Record<string, unknown>[]>([]);
  const [pos, setPos] = useState<Record<string, unknown>[]>([]);
  const [slas, setSlas] = useState<Record<string, unknown>[]>([]);
  const [policies, setPolicies] = useState<Record<string, unknown>[]>([]);
  const [actions, setActions] = useState<Record<string, unknown>[]>([]);
  const [auditLogs, setAuditLogs] = useState<Record<string, unknown>[]>([]);
  const [ingestionJobs, setIngestionJobs] = useState<Record<string, unknown>[]>([]);

  // Graph
  const [graph, setGraph] = useState<{ nodes: GraphNode[]; edges: GraphEdge[] }>({
    nodes: [],
    edges: [],
  });
  const [deptFilter, setDeptFilter] = useState("all");
  const [selectedNodeId, setSelectedNodeId] = useState("sup-apex-silicon");
  const [traversal, setTraversal] = useState<{
    root_label?: string;
    downstream_entities?: Array<{ id: string }>;
    affected_departments: string[];
    paths: Array<{ target_department: string; hop_count: number; explanation: string }>;
  } | null>(null);

  // Crisis & User Problem State
  const [severity, setSeverity] = useState<"low" | "medium" | "high" | "critical">("high");
  const [condPower, setCondPower] = useState(true);
  const [condGpu, setCondGpu] = useState(true);
  const [condSecurity, setCondSecurity] = useState(true);
  const [problemFilter, setProblemFilter] = useState<"all" | "open" | "resolved">("all");

  // New Problem Form
  const [probTitle, setProbTitle] = useState("");
  const [probDesc, setProbDesc] = useState("");
  const [probDept, setProbDept] = useState("procurement");
  const [probCategory, setProbCategory] = useState("gpu_supply_delay");
  const [probEntity, setProbEntity] = useState("po-gpu-2026-884");
  const [probCurrentMetric, setProbCurrentMetric] = useState("14");
  const [probExpectedMetric, setProbExpectedMetric] = useState("2");
  const [probSourceMode, setProbSourceMode] = useState<"simulated" | "real_source">("simulated");
  const [probSeverity, setProbSeverity] = useState<"low" | "medium" | "high" | "critical">("high");
  const [probEvidence, setProbEvidence] = useState("");

  // Department tab
  const [selectedDept, setSelectedDept] = useState<
    "finance" | "infrastructure" | "procurement" | "research_development" | "customer_operations"
  >("infrastructure");

  // AI & Resolution State
  const [intakeAi, setIntakeAi] = useState<HybridIntakeResponse | null>(null);
  const [cloudAi, setCloudAi] = useState<CloudInvestigationBrief | null>(null);
  const [investigation, setInvestigation] = useState<{
    investigation: {
      incident_summary: string;
      root_causes: Array<{ category: string; cause: string; epistemic_status: string; evidence_ref: string }>;
      affected_departments: string[];
      downstream_consequences: string[];
      evidence?: Array<{ source: string; fact: string; observed_at?: string }>;
      confidence_score: number;
    };
    impact_assessment: {
      calculated_impacts: Array<{ domain: string; metric_name: string; value: number; unit: string }>;
      hypothetical_scenarios: Array<{ domain: string; metric_name: string; value: number; unit: string }>;
      total_estimated_exposure_usd: number;
    };
  } | null>(null);

  const [recoveryPlan, setRecoveryPlan] = useState<{
    plan_id: string;
    recommended_strategy_id: string;
    strategies: Array<{
      strategy_id: string;
      name: string;
      summary: string;
      business_continuity_score: number;
      financial_cost_usd: number;
      security_risk_reduction_score: number;
      recovery_time_minutes: number;
      composite_score: number;
      trade_offs: string[];
      risks?: string[];
      actions: Array<{ action_id: string; title: string; target_system?: string; estimated_cost_usd?: number }>;
    }>;
  } | null>(null);

  const fetchEnterpriseSnapshot = useCallback(async () => {
    const [
      ov,
      monRes,
      dcRes,
      gpuRes,
      wlRes,
      finRes,
      poRes,
      slaRes,
      polRes,
      actRes,
      jobRes,
      audRes,
      grRes,
    ] = await Promise.all([
      apiFetch<OverviewData>(`/api/v1/companies/${companyId}/overview`, {}, actor),
      apiFetch<{ monitoring: MonitoringState }>(`/api/v1/companies/${companyId}/monitoring/state`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/datacenters`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/gpu_inventory`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/workloads`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/finance_records`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/purchase_orders`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/service_commitments`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/security_policies`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/actions`, {}, actor),
      apiFetch<{ items: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/entities/ingestion_jobs`, {}, actor),
      apiFetch<{ audit_logs: Record<string, unknown>[] }>(`/api/v1/companies/${companyId}/audit-logs`, {}, actor),
      apiFetch<{ nodes: GraphNode[]; edges: GraphEdge[] }>(
        `/api/v1/companies/${companyId}/dependencies/graph`,
        {},
        actor
      ),
    ]);
    return { ov, monRes, dcRes, gpuRes, wlRes, finRes, poRes, slaRes, polRes, actRes, jobRes, audRes, grRes };
  }, [companyId, actor]);

  const applyEnterpriseSnapshot = useCallback(
    (snap: Awaited<ReturnType<typeof fetchEnterpriseSnapshot>>) => {
      setError(null);
      setOverview(snap.ov);
      setMonitoring(snap.monRes.monitoring);
      setDatacenters(snap.dcRes.items);
      setGpus(snap.gpuRes.items);
      setWorkloads(snap.wlRes.items);
      setFinance(snap.finRes.items);
      setPos(snap.poRes.items);
      setSlas(snap.slaRes.items);
      setPolicies(snap.polRes.items);
      setActions(snap.actRes.items);
      setIngestionJobs(snap.jobRes.items);
      setAuditLogs(snap.audRes.audit_logs);
      setGraph(snap.grRes);
    },
    []
  );

  const refreshAll = useCallback(async () => {
    try {
      const snap = await fetchEnterpriseSnapshot();
      applyEnterpriseSnapshot(snap);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load enterprise state");
    } finally {
      setLoading(false);
    }
  }, [fetchEnterpriseSnapshot, applyEnterpriseSnapshot]);

  useEffect(() => {
    let cancelled = false;
    fetchEnterpriseSnapshot()
      .then((snap) => {
        if (!cancelled) applyEnterpriseSnapshot(snap);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load enterprise state");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [fetchEnterpriseSnapshot, applyEnterpriseSnapshot]);

  // Backend-authoritative polling when Auto-Stream is explicitly enabled by user
  useEffect(() => {
    if (!autoStream || monitoring?.status !== "active") return;
    const ms = Math.max(5000, (monitoring?.interval_seconds || 15) * 1000);
    const id = setInterval(() => {
      apiFetch(`/api/v1/companies/${companyId}/monitoring/tick`, { method: "POST" }, actor)
        .then(() => refreshAll())
        .catch(() => {});
    }, ms);
    return () => clearInterval(id);
  }, [autoStream, monitoring?.status, monitoring?.interval_seconds, companyId, actor, refreshAll]);

  async function handleTraverse(nodeId: string) {
    setSelectedNodeId(nodeId);
    try {
      const res = await apiFetch<{
        root_label?: string;
        downstream_entities?: Array<{ id: string }>;
        affected_departments: string[];
        paths: Array<{ target_department: string; hop_count: number; explanation: string }>;
      }>(`/api/v1/companies/${companyId}/dependencies/traverse/${nodeId}`, {}, actor);
      setTraversal(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Traversal failed");
    }
  }

  async function handleMonitoringControl(command: "start" | "pause" | "resume") {
    setBusy(true);
    setError(null);
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/monitoring/control`,
        { method: "POST", body: JSON.stringify({ command }) },
        actor
      );
      setToast(`Live monitoring ${command}d.`);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Monitoring control failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleMonitoringMode(mode: "synthetic_live" | "external_integration") {
    setBusy(true);
    setError(null);
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/monitoring/mode`,
        { method: "POST", body: JSON.stringify({ mode, interval_seconds: 15 }) },
        actor
      );
      setToast(`Monitoring switched to ${mode.replace("_", " ").toUpperCase()}.`);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to switch monitoring mode");
    } finally {
      setBusy(false);
    }
  }

  async function handleMonitoringTick() {
    setBusy(true);
    setError(null);
    try {
      const res = await apiFetch<{
        skipped: boolean;
        reason?: string;
        created_incident?: { title: string } | null;
      }>(`/api/v1/companies/${companyId}/monitoring/tick`, { method: "POST" }, actor);
      if (res.skipped) {
        setToast(res.reason || "Monitoring paused.");
      } else if (res.created_incident) {
        setToast(`Detection Engine raised incident: ${res.created_incident.title}`);
      } else {
        setToast("Event processed (deduplicated against open incident).");
      }
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Monitoring tick failed");
    } finally {
      setBusy(false);
    }
  }

  async function logAiInferenceAudit(params: {
    task_type: "incident_intake" | "cloud_investigation" | "recovery_reasoning";
    requested_policy: string;
    selected_provider: SelectedAIProvider;
    sdk_inference_source: string;
    model_name: string;
    duration_ms?: number;
    fallback_reason?: string;
  }) {
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/ai-audit`,
        { method: "POST", body: JSON.stringify(params) },
        actor
      );
    } catch {
      // Audit logging must not mask AI result or block operations
    }
  }

  async function handleCreateProblem(
    titleInput: string,
    descInput: string,
    deptInput: string,
    sevInput: "low" | "medium" | "high" | "critical",
    evidenceInput?: string,
    extras?: {
      category?: string;
      entityId?: string;
      currentMetric?: string;
      expectedMetric?: string;
      sourceMode?: "simulated" | "real_source";
    }
  ) {
    setBusy(true);
    setError(null);
    try {
      const curNum = extras?.currentMetric ? Number(extras.currentMetric) : undefined;
      const expNum = extras?.expectedMetric ? Number(extras.expectedMetric) : undefined;
      const res = await apiFetch<{ incident: { title: string; description: string } }>(
        `/api/v1/companies/${companyId}/problems`,
        {
          method: "POST",
          body: JSON.stringify({
            title: titleInput,
            description: descInput,
            department: deptInput,
            severity: sevInput,
            entity_id: extras?.entityId || undefined,
            category_override: extras?.category || undefined,
            current_metric: Number.isFinite(curNum) ? curNum : undefined,
            expected_metric: Number.isFinite(expNum) ? expNum : undefined,
            source_mode: extras?.sourceMode || "simulated",
            evidence_note: evidenceInput || undefined,
          }),
        },
        actor
      );
      const intake = await routeHybridIncidentIntake(
        `${res.incident.title}: ${res.incident.description}`,
        "cloud_first"
      );
      setIntakeAi(intake);
      await logAiInferenceAudit({
        task_type: "incident_intake",
        requested_policy: intake.requestedPolicy,
        selected_provider: intake.selectedProvider,
        sdk_inference_source: intake.sdkInferenceSource,
        model_name: intake.modelName,
        duration_ms: intake.durationMs,
        fallback_reason: intake.error || intake.routeReason,
      });
      setToast(`Created problem & classified via [${intake.badge}].`);
      await refreshAll();
      setScreen("investigation");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create enterprise problem");
    } finally {
      setBusy(false);
    }
  }

  async function handleInjectCrisis() {
    setBusy(true);
    setError(null);
    try {
      const crisisRes = await apiFetch<{ incidents: Array<{ title: string; description: string }> }>(
        `/api/v1/companies/${companyId}/simulation/crisis`,
        {
          method: "POST",
          body: JSON.stringify({
            trigger_power_disruption: condPower,
            trigger_gpu_delay: condGpu,
            trigger_security_misconfig: condSecurity,
            severity,
          }),
        },
        actor
      );
      const concise = crisisRes.incidents.map((i) => `${i.title}: ${i.description}`).join(" | ");
      const intake = await routeHybridIncidentIntake(concise, "cloud_first");
      setIntakeAi(intake);
      await logAiInferenceAudit({
        task_type: "incident_intake",
        requested_policy: intake.requestedPolicy,
        selected_provider: intake.selectedProvider,
        sdk_inference_source: intake.sdkInferenceSource,
        model_name: intake.modelName,
        duration_ms: intake.durationMs,
        fallback_reason: intake.error || intake.routeReason,
      });
      setToast(`3-condition crisis injected & classified via [${intake.badge}].`);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Crisis injection failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleSimControl(command: "pause" | "resume" | "reset") {
    setBusy(true);
    setError(null);
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/simulation/control`,
        { method: "POST", body: JSON.stringify({ command }) },
        actor
      );
      if (command === "reset") {
        setInvestigation(null);
        setRecoveryPlan(null);
        setIntakeAi(null);
        setCloudAi(null);
        setToast("Nexus Technologies reset to clean initial baseline.");
      } else {
        setToast(`Simulation ${command}d.`);
      }
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation control failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleInvestigateAndPlan() {
    setBusy(true);
    setError(null);
    try {
      const invRes = await apiFetch<NonNullable<typeof investigation>>(
        `/api/v1/companies/${companyId}/intelligence/investigate`,
        { method: "POST" },
        actor
      );
      setInvestigation(invRes);

      const plan = await apiFetch<NonNullable<typeof recoveryPlan>>(
        `/api/v1/companies/${companyId}/recovery/plan`,
        { method: "POST" },
        actor
      );
      setRecoveryPlan(plan);

      const cloudBrief = await runCloudInvestigationWithFirebaseAI({
        companyName: overview?.company.name || "Nexus Technologies",
        incidentSummary: invRes.investigation.incident_summary,
        affectedDepartments: invRes.investigation.affected_departments,
        dependencyPaths: invRes.investigation.downstream_consequences.slice(0, 6),
        calculatedConstraints: invRes.impact_assessment.calculated_impacts.map(
          (c) => `${c.metric_name}: ${c.value} ${c.unit}`
        ),
        strategySummaries: plan.strategies.map(
          (s) => `${s.name} (Score ${s.composite_score}/100, Cost $${s.financial_cost_usd})`
        ),
      });
      setCloudAi(cloudBrief);
      await logAiInferenceAudit({
        task_type: "cloud_investigation",
        requested_policy: "cloud_first",
        selected_provider:
          cloudBrief.badge === "CLOUD"
            ? "cloud_gemini"
            : cloudBrief.badge === "ON-DEVICE"
            ? "on_device_nano"
            : "deterministic_fallback",
        sdk_inference_source: cloudBrief.sdkInferenceSource,
        model_name: cloudBrief.modelName,
        duration_ms: cloudBrief.durationMs,
        fallback_reason: cloudBrief.error,
      });
      setToast(`Investigation & Dynamic Resolution complete (Cloud AI: ${cloudBrief.badge}).`);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Investigation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmitApproval(strategyId: string) {
    if (!recoveryPlan) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/approvals`,
        {
          method: "POST",
          body: JSON.stringify({
            plan_id: recoveryPlan.plan_id,
            strategy_id: strategyId,
            risk_tier: "critical",
          }),
        },
        actor
      );
      setToast("Strategy submitted to Approval Center.");
      setScreen("approvals");
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval submission failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleDecideApproval(
    approvalId: string,
    decision: "approved" | "rejected" | "changes_requested"
  ) {
    setBusy(true);
    setError(null);
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/approvals/${approvalId}/decide`,
        {
          method: "POST",
          body: JSON.stringify({
            decision,
            rationale:
              decision === "approved"
                ? "Verified operational continuity and least-privilege IAM remediation."
                : decision === "changes_requested"
                ? "Requested parameter refinement before execution."
                : "Rejected by human decision-maker.",
          }),
        },
        actor
      );
      setToast(`Approval status updated: ${decision}.`);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval decision failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleExecuteAndVerify(approvalId: string) {
    setBusy(true);
    setError(null);
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/execution/run`,
        {
          method: "POST",
          body: JSON.stringify({
            approval_id: approvalId,
            idempotency_key: `exec-${approvalId}`,
          }),
        },
        actor
      );
      await apiFetch(`/api/v1/companies/${companyId}/verification/verify`, { method: "POST" }, actor);
      setToast("Executed approved actions & completed independent verification.");
      await refreshAll();
      setScreen("verification");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Execution failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading || !overview) {
    return (
      <div className="flex-1 flex items-center justify-center text-cyan-300 text-xs font-mono">
        INITIALIZING GOSQR ENTERPRISE COMMAND CENTER...
      </div>
    );
  }

  const m = overview.metrics;
  const primaryDepts = overview.departments.filter((d) => d.is_primary_demo);
  const latestVerification = overview.verifications[overview.verifications.length - 1];
  const affectedEntityIds = Array.from(
    new Set(overview.incidents.flatMap((inc) => inc.affected_entity_ids || []))
  );
  const highlightedTargets = (traversal?.downstream_entities || []).map((e) => e.id);
  const appCheck = getAppCheckStatus();

  // Derived operational metrics from real state
  const powerPct = m.dc1_total_power_mw
    ? Math.round((m.dc1_available_power_mw / m.dc1_total_power_mw) * 100)
    : 100;
  const operationalIndex = Math.max(
    42,
    100 - overview.open_incidents * 11 - m.misconfigured_policies * 14 - m.at_risk_slas * 9
  );
  const healthPct = Math.max(35, operationalIndex - (m.offline_gpus_due_to_power > 0 ? 6 : 0));
  const securityHealthPct = m.misconfigured_policies === 0 ? 98 : 54;

  const affectedDeptsUnion = Array.from(
    new Set(overview.incidents.flatMap((i) => i.affected_departments || []))
  );

  const situationSummary =
    overview.open_incidents > 0
      ? `${overview.open_incidents} active incident(s) across ${
          affectedDeptsUnion.join(", ") || "enterprise"
        }. Most recent: ${overview.incidents[0]?.title}.`
      : "All 5 core departments nominal. Monitoring active across DC-1 power, H100 GPU pools, Apex Silicon supply chain, and IAM policies.";

  const filteredIncidents = overview.incidents.filter((inc) => {
    const matchesStatus =
      problemFilter === "all" ||
      (problemFilter === "open" && inc.status !== "resolved") ||
      (problemFilter === "resolved" && inc.status === "resolved");
    const q = globalSearch.trim().toLowerCase();
    const matchesQuery =
      !q ||
      inc.title.toLowerCase().includes(q) ||
      inc.description.toLowerCase().includes(q) ||
      inc.category.toLowerCase().includes(q);
    return matchesStatus && matchesQuery;
  });

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-[#05070C]">
      {/* THIN ENTERPRISE TOP NAVIGATION BAR */}
      <header className="border-b border-slate-800/90 bg-[#090E17] px-3 py-1.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 pr-2 border-r border-slate-800">
            <Cpu className="h-4 w-4 text-cyan-400" />
            <span className="text-xs font-bold tracking-wider text-white">GOSQR AI</span>
            <span className="text-[10px] font-mono text-slate-500">v2.0</span>
          </div>

          <button
            type="button"
            onClick={onSwitchWorkspace}
            className="rounded border border-slate-800 bg-[#0C1420] px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-cyan-500/40"
          >
            {overview.company.name} {overview.company.is_sample ? "• DEMO" : ""}
          </button>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((o) => !o)}
            className="lg:hidden rounded border border-slate-800 bg-[#0C1420] p-1 text-slate-300"
            aria-label="Toggle Mobile Navigation"
          >
            {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>

          <nav className="hidden lg:flex flex-wrap items-center gap-0.5" aria-label="Primary Navigation">
            {TOP_NAV.map((item) => {
              const active = screen === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setScreen(item.id)}
                  className={`rounded px-2 py-1 text-[11px] font-medium transition ${
                    active
                      ? "bg-[#111C2A] text-cyan-300 border border-cyan-500/40"
                      : "text-slate-400 hover:text-slate-100 border border-transparent"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Right Controls: Search, Notifications, Health, Profile */}
        <div className="flex items-center gap-2 text-[11px]">
          <div className="hidden xl:flex items-center gap-1.5 rounded border border-slate-800 bg-[#05070C] px-2 py-1">
            <Search className="h-3 w-3 text-slate-500" />
            <input
              value={globalSearch}
              onChange={(e) => {
                setGlobalSearch(e.target.value);
                if (e.target.value && screen === "overview") setScreen("problems");
              }}
              placeholder="Search incidents..."
              className="w-28 bg-transparent text-[11px] text-slate-200 placeholder:text-slate-600 focus:outline-none"
            />
          </div>

          <div className="relative">
            <button
              type="button"
              onClick={() => setShowNotifications((s) => !s)}
              className="relative rounded border border-slate-800 bg-[#0C1420] p-1.5 text-slate-300 hover:border-cyan-500/40"
              aria-label="Notifications"
            >
              <Bell className="h-3.5 w-3.5" />
              {overview.open_incidents > 0 && (
                <span className="absolute -top-1 -right-1 h-3.5 w-3.5 rounded-full bg-amber-500 text-[9px] font-bold text-slate-950 flex items-center justify-center">
                  {overview.open_incidents}
                </span>
              )}
            </button>
            {showNotifications && (
              <div className="absolute right-0 mt-1.5 w-72 z-40 gosqr-panel-elevated p-3 space-y-2 text-[11px] shadow-2xl">
                <div className="font-semibold text-white flex justify-between">
                  <span>Enterprise Alerts</span>
                  <button
                    type="button"
                    onClick={() => setShowNotifications(false)}
                    className="text-slate-400 hover:text-white"
                  >
                    Close
                  </button>
                </div>
                {overview.incidents.length === 0 ? (
                  <div className="text-slate-400">No active alerts.</div>
                ) : (
                  overview.incidents.slice(0, 4).map((i) => (
                    <div
                      key={i.incident_id}
                      onClick={() => {
                        setShowNotifications(false);
                        setScreen("problems");
                      }}
                      className="cursor-pointer rounded border border-slate-800 bg-[#05070C] p-2 hover:border-amber-500/40"
                    >
                      <div className="font-medium text-amber-300 truncate">{i.title}</div>
                      <div className="text-slate-500 uppercase text-[10px]">{i.severity} • {i.status}</div>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>

          <span className="hidden md:inline-flex items-center gap-1 rounded border border-slate-800 bg-[#0C1420] px-2 py-1 text-slate-300 tabular-nums">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                overview.open_incidents > 0 ? "bg-amber-400" : "bg-emerald-400"
              }`}
            />
            {operationalIndex}% INDEX
          </span>

          {isAuthenticated ? (
            <span
              title="Authoritative role resolved by backend from Firebase ID token / membership"
              className="rounded border border-cyan-500/35 bg-[#0C1420] px-2.5 py-1 text-[11px] font-medium text-cyan-300"
            >
              Role: {(overview.actor_role || "analyst").replace("_", " ").toUpperCase()}
            </span>
          ) : (
            <select
              value={overview.actor_role || actor.role}
              onChange={(e) => onActorRoleChange(e.target.value)}
              aria-label="Active Demo Role"
              className="rounded border border-slate-800 bg-[#0C1420] px-2 py-1 text-[11px] text-slate-200"
            >
              <option value="operations_director">Demo: Ops Director</option>
              <option value="company_admin">Demo: Company Admin</option>
              <option value="analyst">Demo: Analyst</option>
              <option value="viewer">Demo: Viewer</option>
            </select>
          )}

          <button
            type="button"
            onClick={() => handleSimControl("reset")}
            disabled={busy}
            title="Reset Demo Baseline"
            className="rounded border border-slate-800 bg-[#0C1420] p-1.5 text-slate-300 hover:border-cyan-500/40"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </header>

      {/* Mobile Companion Drawer (< lg) */}
      {mobileMenuOpen && (
        <div className="lg:hidden border-b border-slate-800 bg-[#090E17] p-3 grid grid-cols-2 sm:grid-cols-3 gap-1.5">
          {TOP_NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                setScreen(item.id);
                setMobileMenuOpen(false);
              }}
              className={`rounded px-2.5 py-2 text-left text-xs font-medium ${
                screen === item.id
                  ? "bg-[#111C2A] text-cyan-300 border border-cyan-500/40"
                  : "bg-[#0C1420] text-slate-300 border border-slate-800"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      )}

      {/* Main Content Area */}
      <main className="flex-1 overflow-y-auto p-3 md:p-4 space-y-3">
        {toast && (
          <div className="rounded border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300 flex justify-between items-center">
            <span>{toast}</span>
            <button type="button" onClick={() => setToast(null)} className="text-emerald-400 text-[11px]">
              Dismiss
            </button>
          </div>
        )}
        {error && (
          <div className="rounded border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-300 flex justify-between items-center">
            <span>{error}</span>
            <button type="button" onClick={() => setError(null)} className="text-rose-400 text-[11px]">
              Dismiss
            </button>
          </div>
        )}

        {/* ============================================================
            1. EXECUTIVE COMMAND CENTER (OVERVIEW)
           ============================================================ */}
        {screen === "overview" && (
          <div className="space-y-3">
            {/* 3-Column Command Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-3">
              {/* LEFT INTELLIGENCE PANEL */}
              <div className="lg:col-span-3 space-y-3">
                {/* Operational Index */}
                <div className="gosqr-panel p-3.5 space-y-2.5">
                  <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-slate-400">
                    <span>Operational Index</span>
                    <span className="text-amber-400">LIVE</span>
                  </div>
                  <div className="flex items-baseline justify-between">
                    <span className="text-3xl font-semibold text-white tabular-nums">
                      {operationalIndex}.0<span className="text-sm text-slate-400">%</span>
                    </span>
                    <svg viewBox="0 0 90 28" className="w-24 h-7">
                      <polyline
                        fill="none"
                        stroke="#f59e0b"
                        strokeWidth="1.6"
                        points={
                          overview.open_incidents > 0
                            ? "0,8 18,10 36,9 54,16 72,22 90,24"
                            : "0,22 18,19 36,16 54,14 72,9 90,6"
                        }
                      />
                    </svg>
                  </div>
                  <div className="grid grid-cols-3 gap-1.5 pt-1 text-[10px]">
                    <div className="rounded border border-slate-800 bg-[#090E17] p-1.5">
                      <div className="text-slate-500">POWER</div>
                      <div className="text-white font-semibold tabular-nums">{powerPct}%</div>
                    </div>
                    <div className="rounded border border-slate-800 bg-[#090E17] p-1.5">
                      <div className="text-slate-500">GPUs</div>
                      <div className="text-white font-semibold tabular-nums">{m.total_available_gpus}</div>
                    </div>
                    <div className="rounded border border-slate-800 bg-[#090E17] p-1.5">
                      <div className="text-slate-500">SLAs</div>
                      <div className="text-white font-semibold tabular-nums">{m.at_risk_slas} risk</div>
                    </div>
                  </div>
                </div>

                {/* Operational Activity / Cognitive Load */}
                <div className="gosqr-panel p-3.5 space-y-2.5">
                  <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-slate-400">
                    <span>Operational Activity</span>
                    <span className="text-cyan-300">
                      {monitoring?.events_processed ?? 0} EVENTS
                    </span>
                  </div>
                  <div className="flex items-end gap-1 h-12 pt-1">
                    {[35, 52, 48, 70, 62, 85, 58, 74, 90, 64, 78, overview.open_incidents > 0 ? 96 : 44].map(
                      (h, i) => (
                        <div
                          key={i}
                          className={`flex-1 rounded-t-xs ${
                            i === 11 && overview.open_incidents > 0 ? "bg-amber-400" : "bg-amber-500/75"
                          }`}
                          style={{ height: `${h}%` }}
                        />
                      )
                    )}
                  </div>
                  <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] pt-1">
                    <div className="flex justify-between">
                      <span className="text-slate-400">Monitoring</span>
                      <span className="text-cyan-300 tabular-nums uppercase">{monitoring?.status || "active"}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Incidents</span>
                      <span className="text-white tabular-nums">{overview.open_incidents}</span>
                    </div>
                  </div>
                </div>

                {/* System Diagnostics */}
                <div className="gosqr-panel p-3.5 space-y-1.5 text-[11px]">
                  <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-slate-400 mb-1">
                    <span>System Diagnostics</span>
                    <span className="text-emerald-400">NOMINAL</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Graph Topology</span>
                    <span className="text-white tabular-nums">{graph.nodes.length}N / {graph.edges.length}E</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">App Check</span>
                    <span className="text-cyan-300">{appCheck.mode}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">IAM Compliance</span>
                    <span className={m.misconfigured_policies > 0 ? "text-rose-400" : "text-emerald-400"}>
                      {m.misconfigured_policies === 0 ? "100%" : `${m.misconfigured_policies} Violation`}
                    </span>
                  </div>
                </div>

                {/* Enterprise Health Ring */}
                <div className="gosqr-panel p-3.5 flex items-center justify-between gap-3">
                  <CircularGauge
                    pct={healthPct}
                    label="HEALTH"
                    color={healthPct < 75 ? "#f59e0b" : "#22d3ee"}
                  />
                  <div className="flex-1 space-y-2">
                    <div className="text-xs font-semibold text-white">Enterprise Readiness</div>
                    <button
                      type="button"
                      onClick={() => setScreen("problems")}
                      className="w-full rounded border border-amber-500/40 bg-amber-500/15 py-1.5 text-[11px] font-semibold text-amber-300 hover:bg-amber-500/25"
                    >
                      Crisis Simulator →
                    </button>
                  </div>
                </div>
              </div>

              {/* CENTER: NEURAL ENTERPRISE GLOBE + CONTEXTUAL QUESTION */}
              <div className="lg:col-span-6 flex flex-col">
                <NeuralEnterpriseGlobe
                  companyName={overview.company.name}
                  nodes={graph.nodes}
                  edges={graph.edges}
                  affectedEntityIds={affectedEntityIds}
                  openIncidents={overview.open_incidents}
                  slaExposureUsd={m.sla_penalty_exposure_usd}
                  affectedDepartments={affectedDeptsUnion}
                  situationSummary={situationSummary}
                  lastUpdated={new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  selectedNodeId={selectedNodeId}
                  onSelectNode={(id) => {
                    handleTraverse(id);
                    setScreen("graph");
                  }}
                  onOpenInvestigation={() => setScreen("investigation")}
                  onDispatchProblem={(txt) =>
                    handleCreateProblem(
                      txt.slice(0, 72),
                      txt,
                      "procurement",
                      "high"
                    )
                  }
                />
              </div>

              {/* RIGHT INTELLIGENCE PANEL */}
              <div className="lg:col-span-3 space-y-3">
                {/* Intelligence Engines (accurately labelled) */}
                <div className="gosqr-panel p-3.5 space-y-2">
                  <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-slate-400">
                    <span>Intelligence Engines</span>
                    <span className="text-cyan-300">5 ACTIVE</span>
                  </div>
                  {[
                    {
                      name: "Monitoring Engine",
                      task: monitoring?.status === "active" ? "Streaming nexus telemetry" : "Paused",
                      pct: monitoring?.status === "active" ? 96 : 20,
                    },
                    {
                      name: "Detection Engine",
                      task: `${overview.open_incidents} open incident(s)`,
                      pct: overview.open_incidents > 0 ? 100 : 75,
                    },
                    {
                      name: "Investigation Engine",
                      task: investigation ? "Root causes mapped" : "Standby",
                      pct: investigation ? 100 : 40,
                    },
                    {
                      name: "Resolution Engine",
                      task: recoveryPlan ? `${recoveryPlan.strategies.length} strategies` : "Ready",
                      pct: recoveryPlan ? 100 : 35,
                    },
                    {
                      name: "Verification Engine",
                      task: latestVerification ? latestVerification.overall_status : "Awaiting execution",
                      pct: latestVerification ? 100 : 25,
                    },
                  ].map((eng) => (
                    <div key={eng.name} className="rounded border border-slate-800 bg-[#090E17] p-2 text-[11px]">
                      <div className="flex justify-between font-medium text-white">
                        <span>{eng.name}</span>
                        <span className="text-amber-400 tabular-nums">{eng.pct}%</span>
                      </div>
                      <div className="text-[10px] text-slate-400 truncate mt-0.5">{eng.task}</div>
                    </div>
                  ))}
                </div>

                {/* Suggested Actions */}
                <div className="gosqr-panel p-3.5 space-y-2 text-[11px]">
                  <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-slate-400">
                    <span>Suggested Actions</span>
                    <span className="text-amber-400">POLICY GATED</span>
                  </div>
                  {overview.approvals.filter((a) => a.status === "pending_approval").length > 0 ? (
                    overview.approvals
                      .filter((a) => a.status === "pending_approval")
                      .map((a) => (
                        <button
                          key={a.approval_id}
                          type="button"
                          onClick={() => setScreen("approvals")}
                          className="w-full text-left rounded border border-amber-500/35 bg-amber-500/10 p-2 hover:bg-amber-500/20"
                        >
                          <div className="font-semibold text-amber-200">
                            Review Approval {a.approval_id}
                          </div>
                          <div className="text-[10px] text-slate-300">
                            Strategy: {a.strategy_id} • Requires human sign-off
                          </div>
                        </button>
                      ))
                  ) : overview.open_incidents > 0 ? (
                    <button
                      type="button"
                      onClick={() => setScreen("investigation")}
                      className="w-full text-left rounded border border-cyan-500/35 bg-cyan-500/10 p-2 hover:bg-cyan-500/20"
                    >
                      <div className="font-semibold text-cyan-200">Investigate Open Incidents</div>
                      <div className="text-[10px] text-slate-300">
                        Run Cloud AI + Python constraint analysis
                      </div>
                    </button>
                  ) : (
                    <div className="text-slate-400">No pending actions. Inject crisis or create a problem.</div>
                  )}
                </div>

                {/* Enterprise Insights */}
                <div className="gosqr-panel p-3.5 space-y-1.5 text-[11px]">
                  <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                    Enterprise Insights
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">SLA Penalty Exposure</span>
                    <span className="text-white font-semibold tabular-nums">
                      ${m.sla_penalty_exposure_usd.toLocaleString()}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Offline H100 GPUs</span>
                    <span className="text-white font-semibold tabular-nums">{m.offline_gpus_due_to_power}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Delayed POs</span>
                    <span className="text-white font-semibold tabular-nums">{m.delayed_purchase_orders}</span>
                  </div>
                </div>
              </div>
            </div>

            {/* BOTTOM INTELLIGENCE STRIP (5 COMPACT CARDS) */}
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-3">
              {/* 1. Dependency Graph Preview */}
              <button
                type="button"
                onClick={() => setScreen("graph")}
                className="gosqr-panel p-3 text-left hover:border-cyan-500/40 transition"
              >
                <div className="flex justify-between text-[10px] font-mono uppercase text-slate-400 mb-2">
                  <span>Dependency Graph</span>
                  <span className="text-cyan-300">{graph.nodes.length} NODES</span>
                </div>
                <svg viewBox="0 0 180 64" className="w-full h-14">
                  <line x1="20" y1="32" x2="70" y2="16" stroke="#22d3ee" strokeOpacity="0.45" />
                  <line x1="20" y1="32" x2="70" y2="48" stroke="#f59e0b" strokeOpacity="0.6" />
                  <line x1="70" y1="16" x2="125" y2="32" stroke="#22d3ee" strokeOpacity="0.45" />
                  <line x1="70" y1="48" x2="125" y2="32" stroke="#f59e0b" strokeOpacity="0.6" />
                  <line x1="125" y1="32" x2="165" y2="32" stroke="#22d3ee" strokeOpacity="0.45" />
                  {[
                    [20, 32],
                    [70, 16],
                    [70, 48],
                    [125, 32],
                    [165, 32],
                  ].map(([cx, cy], idx) => (
                    <circle key={idx} cx={cx} cy={cy} r="3.5" fill={idx === 2 ? "#f59e0b" : "#22d3ee"} />
                  ))}
                </svg>
              </button>

              {/* 2. Operational Throughput */}
              <div className="gosqr-panel p-3">
                <div className="flex justify-between text-[10px] font-mono uppercase text-slate-400 mb-1">
                  <span>Operational Throughput</span>
                  <span className="text-amber-400">WEEK</span>
                </div>
                <div className="text-lg font-semibold text-white tabular-nums">
                  {auditLogs.length} <span className="text-[11px] font-normal text-slate-400">audit ops</span>
                </div>
                <div className="flex items-end gap-1 h-8 mt-1">
                  {[40, 60, 50, 75, 65, 85, 70].map((v, i) => (
                    <div key={i} className="flex-1 bg-amber-500/80 rounded-t-xs" style={{ height: `${v}%` }} />
                  ))}
                </div>
              </div>

              {/* 3. Risk / Security Health */}
              <div className="gosqr-panel p-3 flex items-center gap-3">
                <CircularGauge
                  pct={securityHealthPct}
                  label="SEC"
                  color={m.misconfigured_policies > 0 ? "#ef4444" : "#10b981"}
                />
                <div className="text-[11px] space-y-0.5">
                  <div className="font-semibold text-white">Security Health</div>
                  <div className="text-slate-400">Policies: {policies.length}</div>
                  <div className={m.misconfigured_policies > 0 ? "text-rose-400" : "text-emerald-400"}>
                    {m.misconfigured_policies} misconfigured
                  </div>
                </div>
              </div>

              {/* 4. Resource Utilisation */}
              <div className="gosqr-panel p-3 space-y-2 text-[11px]">
                <div className="text-[10px] font-mono uppercase text-slate-400">Resource Utilisation</div>
                <ProgressBar label={`DC-1 Power (${m.dc1_available_power_mw} MW)`} pct={powerPct} alert={powerPct < 75} />
                <ProgressBar
                  label={`GPU Avail (${m.total_available_gpus} units)`}
                  pct={Math.min(100, Math.round((m.total_available_gpus / 64) * 100))}
                  alert={m.offline_gpus_due_to_power > 0}
                />
              </div>

              {/* 5. Department Activity */}
              <div className="gosqr-panel p-3 space-y-1 text-[11px]">
                <div className="text-[10px] font-mono uppercase text-slate-400 mb-1">5 Core Departments</div>
                {primaryDepts.map((d) => (
                  <div key={d.department_id} className="flex justify-between">
                    <span className="text-slate-300 truncate">{d.name}</span>
                    <span className="text-emerald-400 tabular-nums">{d.data_coverage_pct}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ============================================================
            2. ENTERPRISE INTELLIGENCE GRAPH
           ============================================================ */}
        {screen === "graph" && (
          <div className="gosqr-panel p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-white">Enterprise Intelligence Graph</h2>
                <p className="text-xs text-slate-400">
                  Zoom, pan, filter by department, and click any node to inspect upstream/downstream blast radius.
                </p>
              </div>
              <select
                value={deptFilter}
                onChange={(e) => setDeptFilter(e.target.value)}
                className="rounded border border-slate-700 bg-[#05070C] px-3 py-1.5 text-xs text-white"
              >
                <option value="all">All 5 Departments</option>
                <option value="procurement">Procurement</option>
                <option value="infrastructure">Infrastructure</option>
                <option value="research_development">AI Research</option>
                <option value="customer_operations">Customer Operations</option>
                <option value="finance">Finance</option>
              </select>
            </div>
            <EnterpriseGraph
              nodes={graph.nodes}
              edges={graph.edges}
              selectedNodeId={selectedNodeId}
              affectedEntityIds={affectedEntityIds}
              highlightedTargets={highlightedTargets}
              simStatus={overview.simulation?.status || "idle"}
              departmentFilter={deptFilter}
              onSelectNode={handleTraverse}
            />
            {traversal && (
              <div className="gosqr-panel-elevated p-4 text-xs space-y-2">
                <div className="font-semibold text-white">
                  Blast Radius from {traversal.root_label} ({traversal.paths.length} dependency path(s))
                </div>
                <div className="text-amber-300">
                  Affected Departments: {traversal.affected_departments.join(", ")}
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {traversal.paths.map((p, i) => (
                    <div key={i} className="rounded border border-slate-800 bg-[#05070C] p-2 font-mono text-[11px] text-slate-200">
                      {p.explanation}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* ============================================================
            3. LIVE MONITORING & AUTONOMOUS DISCOVERY
           ============================================================ */}
        {screen === "monitoring" && (
          <div className="space-y-4">
            <div className="gosqr-panel p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-white flex items-center gap-2">
                    <Radio className="h-4 w-4 text-cyan-400" />
                    Autonomous Enterprise Monitoring & Discovery
                  </h2>
                  <p className="text-xs text-slate-400">
                    Combines threshold checks, rolling Z-score baselines, and cross-metric correlation with idempotent cursor persistence.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={monitoring?.mode || "synthetic_live"}
                    onChange={(e) =>
                      handleMonitoringMode(e.target.value as "synthetic_live" | "external_integration")
                    }
                    className="rounded border border-slate-700 bg-[#05070C] px-2.5 py-1.5 text-xs text-cyan-300"
                  >
                    <option value="synthetic_live">Mode: Synthetic Live</option>
                    <option value="external_integration">Mode: External Integration</option>
                  </select>
                  <button
                    type="button"
                    onClick={() => handleMonitoringControl("start")}
                    disabled={busy}
                    className="rounded bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                  >
                    Start / Resume
                  </button>
                  <button
                    type="button"
                    onClick={() => handleMonitoringControl("pause")}
                    disabled={busy}
                    className="rounded border border-slate-700 bg-[#090E17] px-3 py-1.5 text-xs text-slate-200"
                  >
                    Pause
                  </button>
                  <button
                    type="button"
                    onClick={() => setAutoStream((a) => !a)}
                    className={`rounded border px-3 py-1.5 text-xs font-medium ${
                      autoStream
                        ? "border-cyan-400 bg-cyan-500/20 text-cyan-200"
                        : "border-slate-700 bg-[#090E17] text-slate-300"
                    }`}
                  >
                    {autoStream ? "Auto-Stream: ON" : "Auto-Stream: OFF"}
                  </button>
                  <button
                    type="button"
                    onClick={handleMonitoringTick}
                    disabled={busy}
                    className="rounded bg-cyan-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-cyan-500"
                  >
                    Process Next Telemetry Event
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-6 gap-2.5 text-xs">
                <div className="gosqr-panel-elevated p-3">
                  <div className="text-[10px] text-slate-400">Source Mode</div>
                  <div className="font-bold text-cyan-300 uppercase mt-0.5">
                    {(monitoring?.mode || "synthetic_live").replace("_", " ")}
                  </div>
                </div>
                <div className="gosqr-panel-elevated p-3">
                  <div className="text-[10px] text-slate-400">Events Processed</div>
                  <div className="font-bold text-white tabular-nums mt-0.5">
                    {monitoring?.events_processed ?? 0} (Cursor #{monitoring?.event_cursor ?? 0})
                  </div>
                </div>
                <div className="gosqr-panel-elevated p-3">
                  <div className="text-[10px] text-slate-400">Anomalies Detected</div>
                  <div className="font-bold text-amber-300 tabular-nums mt-0.5">
                    {monitoring?.anomalies_detected ?? 0}
                  </div>
                </div>
                <div className="gosqr-panel-elevated p-3">
                  <div className="text-[10px] text-slate-400">Confirmed Incidents</div>
                  <div className="font-bold text-rose-300 tabular-nums mt-0.5">
                    {monitoring?.confirmed_incidents_count ?? 0}
                  </div>
                </div>
                <div className="gosqr-panel-elevated p-3">
                  <div className="text-[10px] text-slate-400">Suppressed Duplicates</div>
                  <div className="font-bold text-emerald-300 tabular-nums mt-0.5">
                    {monitoring?.suppressed_duplicates ?? 0}
                  </div>
                </div>
                <div className="gosqr-panel-elevated p-3">
                  <div className="text-[10px] text-slate-400">Last Event</div>
                  <div className="font-semibold text-slate-200 tabular-nums mt-0.5 truncate">
                    {monitoring?.last_event_at ? new Date(monitoring.last_event_at).toLocaleTimeString() : "—"}
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-semibold text-slate-300">
                  Live Telemetry & Autonomous Discovery Stream
                </div>
                {(!monitoring?.event_stream || monitoring.event_stream.length === 0) ? (
                  <div className="text-xs text-slate-500">
                    No telemetry received yet. Click &quot;Process Next Telemetry Event&quot; or enable Auto-Stream.
                  </div>
                ) : (
                  monitoring.event_stream.map((ev) => {
                    const originLabel =
                      ev.data_origin === "external_connected"
                        ? "EXTERNAL CONNECTED DATA"
                        : ev.data_origin === "user_uploaded"
                        ? "USER-UPLOADED DATA"
                        : "SYNTHETIC LIVE DATA";
                    return (
                      <div key={ev.event_id} className="rounded border border-slate-800 bg-[#05070C] p-3 text-xs space-y-1">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-white">
                              {ev.event_type} <span className="text-cyan-400">({ev.department} → {ev.entity_id})</span>
                            </span>
                            <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[9px] font-mono text-slate-300">
                              {originLabel}
                            </span>
                          </div>
                          <div className="flex items-center gap-2 text-[10px]">
                            <span
                              className={`rounded px-2 py-0.5 font-semibold uppercase ${
                                ev.discovery_state === "confirmed_incident"
                                  ? "bg-rose-500/20 text-rose-300"
                                  : ev.discovery_state === "suspected_problem" || ev.discovery_state === "anomaly_detected"
                                  ? "bg-amber-500/20 text-amber-300"
                                  : "bg-emerald-500/15 text-emerald-300"
                              }`}
                            >
                              {ev.discovery_state || "normal"}
                            </span>
                            {ev.confidence !== undefined && (
                              <span className="text-slate-400 tabular-nums">
                                Conf: {Math.round(ev.confidence * 100)}%
                              </span>
                            )}
                          </div>
                        </div>
                        <div className="text-slate-400">{ev.description}</div>
                        {ev.detection_reason && (
                          <div className="text-[11px] text-cyan-300 font-mono">
                            Reason: {ev.detection_reason}
                          </div>
                        )}
                      </div>
                    );
                  })
                )}
              </div>
            </div>

            {/* External Integration Connector Architecture */}
            <div className="gosqr-panel p-5 space-y-3">
              <div>
                <h3 className="text-sm font-bold text-white">
                  Extensible Data Source Connectors (Architecture Ready)
                </h3>
                <p className="text-xs text-slate-400">
                  Synthetic Live Mode is active for the hackathon demo. External enterprise connectors below define authenticated ingestion contracts and remain unconfigured until live credentials are supplied.
                </p>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                {(monitoring?.connectors || []).map((c) => (
                  <div key={c.connector_id} className="gosqr-panel-elevated p-3 space-y-1">
                    <div className="flex justify-between items-center">
                      <span className="font-semibold text-white">{c.name}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[9px] font-bold uppercase ${
                          c.status === "active"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : "bg-slate-800 text-slate-400"
                        }`}
                      >
                        {c.status}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400">Domain: {c.domain}</div>
                    <div className="text-[10px] text-slate-500">Auth: {c.auth_boundary}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ============================================================
            4. PROBLEM DETECTION & CRISIS SIMULATION
           ============================================================ */}
        {screen === "problems" && (
          <div className="space-y-4">
            {/* Detected & Created Incidents */}
            <div className="gosqr-panel p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-white">Problem Detection Center</h2>
                  <p className="text-xs text-slate-400">
                    Auto-detected, user-created, imported-data, and simulated enterprise incidents.
                  </p>
                </div>
                <div className="flex gap-2">
                  {(["all", "open", "resolved"] as const).map((f) => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => setProblemFilter(f)}
                      className={`rounded px-3 py-1 text-xs capitalize ${
                        problemFilter === f
                          ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
                          : "bg-[#090E17] text-slate-400 border border-slate-800"
                      }`}
                    >
                      {f}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => setScreen("new_problem")}
                    className="rounded bg-amber-500 px-3 py-1 text-xs font-semibold text-slate-950"
                  >
                    + Create Problem
                  </button>
                </div>
              </div>

              {filteredIncidents.length === 0 ? (
                <div className="text-xs text-slate-500">No incidents matching filter.</div>
              ) : (
                <div className="space-y-2">
                  {filteredIncidents.map((inc) => (
                    <div key={inc.incident_id} className="rounded border border-slate-800 bg-[#05070C] p-3.5 text-xs flex flex-wrap justify-between gap-3">
                      <div className="space-y-1 max-w-3xl">
                        <div className="font-semibold text-white">{inc.title}</div>
                        <div className="text-slate-400">{inc.description}</div>
                        <div className="text-[11px] text-slate-500">
                          Origin: <span className="text-cyan-300">{inc.origin || "simulated"}</span> •
                          Departments: {inc.affected_departments.join(", ")}
                        </div>
                      </div>
                      <div className="flex flex-col items-end justify-between gap-2">
                        <span className="rounded bg-rose-500/15 border border-rose-500/30 px-2 py-0.5 text-[10px] font-semibold text-rose-300 uppercase">
                          {inc.severity} • {inc.status}
                        </span>
                        <button
                          type="button"
                          onClick={() => setScreen("investigation")}
                          className="text-cyan-400 hover:underline text-[11px]"
                        >
                          Investigate →
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Preserved Flagship 3-Condition Crisis Simulator */}
            <div className="gosqr-panel p-5 space-y-4">
              <h3 className="text-sm font-bold text-white">
                Nexus Technologies Flagship 3-Condition Crisis Simulator
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                <label className="flex items-start gap-2 rounded border border-slate-800 bg-[#05070C] p-3 cursor-pointer">
                  <input type="checkbox" checked={condPower} onChange={(e) => setCondPower(e.target.checked)} />
                  <div>
                    <div className="font-semibold text-white">1. Power Supply Disruption</div>
                    <div className="text-slate-400 mt-0.5">Reduces DC-1 power MW & takes H100 GPUs offline.</div>
                  </div>
                </label>
                <label className="flex items-start gap-2 rounded border border-slate-800 bg-[#05070C] p-3 cursor-pointer">
                  <input type="checkbox" checked={condGpu} onChange={(e) => setCondGpu(e.target.checked)} />
                  <div>
                    <div className="font-semibold text-white">2. GPU Supply Chain Delay</div>
                    <div className="text-slate-400 mt-0.5">Delays Apex Silicon PO-2026-884 (32x H100).</div>
                  </div>
                </label>
                <label className="flex items-start gap-2 rounded border border-slate-800 bg-[#05070C] p-3 cursor-pointer">
                  <input type="checkbox" checked={condSecurity} onChange={(e) => setCondSecurity(e.target.checked)} />
                  <div>
                    <div className="font-semibold text-white">3. Independent Security Exposure</div>
                    <div className="text-slate-400 mt-0.5">Over-permissive service account (independent of power loss).</div>
                  </div>
                </label>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value as typeof severity)}
                  className="rounded border border-slate-700 bg-[#05070C] px-3 py-1.5 text-xs text-white"
                >
                  <option value="low">Severity: Low (20%)</option>
                  <option value="medium">Severity: Medium (35%)</option>
                  <option value="high">Severity: High (50%)</option>
                  <option value="critical">Severity: Critical (65%)</option>
                </select>
                <button
                  type="button"
                  onClick={handleInjectCrisis}
                  disabled={busy}
                  className="flex items-center gap-1.5 rounded bg-rose-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-rose-500"
                >
                  <Play className="h-3.5 w-3.5" /> Start Combined Crisis Simulation
                </button>
                <button
                  type="button"
                  onClick={() => handleSimControl("pause")}
                  disabled={busy}
                  className="flex items-center gap-1 rounded border border-slate-700 bg-[#090E17] px-3 py-1.5 text-xs text-slate-200"
                >
                  <Pause className="h-3.5 w-3.5" /> Pause
                </button>
                <button
                  type="button"
                  onClick={() => handleSimControl("reset")}
                  disabled={busy}
                  className="flex items-center gap-1 rounded border border-slate-700 bg-[#090E17] px-3 py-1.5 text-xs text-slate-200"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Reset
                </button>
              </div>
              {intakeAi && (
                <div className="rounded border border-cyan-500/30 bg-[#05070C] p-3 text-xs space-y-1">
                  <div className="flex justify-between">
                    <span className="font-semibold text-white">On-Device Incident Classification</span>
                    <InferenceBadge badge={intakeAi.badge} />
                  </div>
                  {intakeAi.data ? (
                    <div className="text-slate-300">
                      Category: <strong>{intakeAi.data.incidentCategory}</strong> • Severity:{" "}
                      <strong>{intakeAi.data.severity}</strong> • SDK Source:{" "}
                      <code>{intakeAi.sdkInferenceSource}</code>
                    </div>
                  ) : (
                    <div className="text-amber-300">{intakeAi.error}</div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ============================================================
            5. CREATE NEW ENTERPRISE PROBLEM
           ============================================================ */}
        {screen === "new_problem" && (
          <div className="gosqr-panel p-5 space-y-4 max-w-3xl">
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <PlusCircle className="h-4 w-4 text-amber-400" />
                Create New Enterprise Problem
              </h2>
              <p className="text-xs text-slate-400">
                Choose a template or describe an unfamiliar problem. GOSQR updates operational state,
                publishes to monitoring, runs Device AI intake, and prepares investigation.
              </p>
            </div>

            <div className="flex flex-wrap gap-1.5 text-[11px]">
              {[
                {
                  label: "Power Drop (12→6 MW)",
                  title: "Data Centre Power Capacity Drop",
                  desc: "Data centre available power has dropped from 12 MW to 6 MW on Austin DC-1.",
                  dept: "infrastructure",
                  cat: "power_disruption",
                  entity: "dc-austin-1",
                  cur: "6",
                  exp: "12",
                },
                {
                  label: "GPU Supplier Delay",
                  title: "Critical GPU Supplier Shipment Delay",
                  desc: "Our critical GPU supplier has unexpectedly delayed PO-2026-884 shipment by 14 days.",
                  dept: "procurement",
                  cat: "gpu_supply_delay",
                  entity: "po-gpu-2026-884",
                  cur: "14",
                  exp: "2",
                },
                {
                  label: "Finance Budget Overrun",
                  title: "Infrastructure Ops Budget Overspend",
                  desc: "Monthly infrastructure operating spend exceeded $650,000 budget threshold.",
                  dept: "finance",
                  cat: "operational",
                  entity: "fin-infra-ops",
                  cur: "745000",
                  exp: "650000",
                },
              ].map((tpl) => (
                <button
                  key={tpl.label}
                  type="button"
                  onClick={() => {
                    setProbTitle(tpl.title);
                    setProbDesc(tpl.desc);
                    setProbDept(tpl.dept);
                    setProbCategory(tpl.cat);
                    setProbEntity(tpl.entity);
                    setProbCurrentMetric(tpl.cur);
                    setProbExpectedMetric(tpl.exp);
                  }}
                  className="rounded border border-slate-700 bg-[#090E17] px-2.5 py-1 text-cyan-300 hover:border-cyan-500/40"
                >
                  Template: {tpl.label}
                </button>
              ))}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleCreateProblem(probTitle, probDesc, probDept, probSeverity, probEvidence, {
                  category: probCategory,
                  entityId: probEntity,
                  currentMetric: probCurrentMetric,
                  expectedMetric: probExpectedMetric,
                  sourceMode: probSourceMode,
                });
              }}
              className="space-y-3 text-xs"
            >
              <div>
                <label className="block text-slate-400 mb-1">Problem Title</label>
                <input
                  required
                  value={probTitle}
                  onChange={(e) => setProbTitle(e.target.value)}
                  placeholder="e.g., Critical GPU Supplier Shipment Delay"
                  className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Description</label>
                <textarea
                  required
                  rows={3}
                  value={probDesc}
                  onChange={(e) => setProbDesc(e.target.value)}
                  placeholder="Describe the operational problem and observed impact..."
                  className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-slate-400 mb-1">Department</label>
                  <select
                    value={probDept}
                    onChange={(e) => setProbDept(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white"
                  >
                    <option value="procurement">Procurement</option>
                    <option value="infrastructure">Infrastructure</option>
                    <option value="finance">Finance</option>
                    <option value="research_development">AI Research</option>
                    <option value="customer_operations">Customer Operations</option>
                    <option value="security_compliance">Security & Compliance</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Category</label>
                  <select
                    value={probCategory}
                    onChange={(e) => setProbCategory(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white"
                  >
                    <option value="gpu_supply_delay">GPU Supply Delay</option>
                    <option value="power_disruption">Power Disruption</option>
                    <option value="security_exposure">Security Exposure</option>
                    <option value="operational">Operational / Budget / SLA</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Affected Resource</label>
                  <select
                    value={probEntity}
                    onChange={(e) => setProbEntity(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white"
                  >
                    <option value="po-gpu-2026-884">PO-2026-884 (32x H100)</option>
                    <option value="dc-austin-1">Austin Core DC-1</option>
                    <option value="gpu-pool-dc1-h100">DC-1 H100 Pool</option>
                    <option value="wl-rnd-foundation-v4">Nexus-Core v4 Training</option>
                    <option value="sla-meridian-01">Meridian SLA (99.95%)</option>
                    <option value="fin-infra-ops">Finance Infra Ledger</option>
                    <option value="pol-migration-svc">Migration Service Account</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div>
                  <label className="block text-slate-400 mb-1">Current Metric</label>
                  <input
                    value={probCurrentMetric}
                    onChange={(e) => setProbCurrentMetric(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white tabular-nums"
                  />
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Expected Baseline</label>
                  <input
                    value={probExpectedMetric}
                    onChange={(e) => setProbExpectedMetric(e.target.value)}
                    className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white tabular-nums"
                  />
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Severity</label>
                  <select
                    value={probSeverity}
                    onChange={(e) => setProbSeverity(e.target.value as typeof probSeverity)}
                    className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white"
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-400 mb-1">Source Mode</label>
                  <select
                    value={probSourceMode}
                    onChange={(e) => setProbSourceMode(e.target.value as typeof probSourceMode)}
                    className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white"
                  >
                    <option value="simulated">SIMULATED</option>
                    <option value="real_source">REAL SOURCE</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-slate-400 mb-1">Supporting Evidence / Constraint Note (Optional)</label>
                <input
                  value={probEvidence}
                  onChange={(e) => setProbEvidence(e.target.value)}
                  placeholder="e.g., Carrier notice #AX-901, 14-day customs hold"
                  className="w-full rounded border border-slate-700 bg-[#05070C] px-3 py-2 text-white"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="rounded bg-amber-500 px-5 py-2 font-semibold text-slate-950 hover:bg-amber-400"
              >
                {busy ? "Submitting & Classifying..." : "Create Problem & Start Investigation"}
              </button>
            </form>
          </div>
        )}

        {/* ============================================================
            6. DATA INTEGRATION
           ============================================================ */}
        {screen === "data" && (
          <div className="space-y-4">
            <div className="gosqr-panel p-5">
              <h2 className="text-base font-bold text-white mb-3">Data Integration & Intelligence</h2>
              <DataIntegrationPanel companyId={companyId} actor={actor} onCommitted={refreshAll} />
            </div>
            <div className="gosqr-panel p-5 space-y-2">
              <h3 className="text-xs font-semibold uppercase text-slate-400">Import History & Provenance</h3>
              <DataTable rows={ingestionJobs} />
            </div>
          </div>
        )}

        {/* ============================================================
            7. AI INVESTIGATION WORKSPACE (3-COLUMN SRE TRIAGE)
           ============================================================ */}
        {screen === "investigation" && (
          <div className="space-y-4">
            <div className="gosqr-panel p-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-white">AI Investigation Workspace</h2>
                <p className="text-xs text-slate-400">
                  3-column SRE triage combining deterministic Python analysis with Firebase AI Logic Cloud Gemini.
                </p>
              </div>
              <button
                type="button"
                onClick={handleInvestigateAndPlan}
                disabled={busy}
                className="rounded bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
              >
                {busy ? "Investigating..." : "Run Investigation & Generate Strategies"}
              </button>
            </div>

            {investigation ? (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 text-xs">
                {/* LEFT: Incident Info, Evidence, Affected Depts */}
                <div className="lg:col-span-3 gosqr-panel p-4 space-y-3">
                  <div className="text-[10px] font-mono uppercase text-cyan-300">Evidence & Affected Depts</div>
                  <div className="flex flex-wrap gap-1">
                    {investigation.investigation.affected_departments.map((d) => (
                      <span key={d} className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-200">
                        {d}
                      </span>
                    ))}
                  </div>
                  <div className="space-y-2">
                    {(investigation.investigation.evidence || []).map((ev, i) => (
                      <div key={i} className="rounded border border-slate-800 bg-[#05070C] p-2">
                        <div className="text-cyan-400 font-mono text-[10px]">{ev.source}</div>
                        <div className="text-slate-300 mt-0.5">{ev.fact}</div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* CENTER: Executive Summary, Root Causes, Cloud AI */}
                <div className="lg:col-span-6 space-y-3">
                  {cloudAi && (
                    <div className="gosqr-panel p-4 space-y-2 border-indigo-500/35">
                      <div className="flex justify-between items-center">
                        <span className="font-bold text-indigo-200">
                          Firebase AI Logic Cloud Analysis (`ONLY_IN_CLOUD`)
                        </span>
                        <InferenceBadge badge={cloudAi.badge} />
                      </div>
                      {cloudAi.error ? (
                        <div className="text-amber-300">
                          Cloud AI unavailable ({cloudAi.error}). Deterministic findings below remain active.
                        </div>
                      ) : (
                        <div className="space-y-1.5 text-slate-200">
                          <div className="text-[11px] text-indigo-300">
                            SDK Source: <code>{cloudAi.sdkInferenceSource}</code> • Model: <code>{cloudAi.modelName}</code>
                          </div>
                          <p><strong>Executive Summary:</strong> {cloudAi.executiveSummary}</p>
                          <p><strong>Dependency Interpretation:</strong> {cloudAi.dependencyInterpretation}</p>
                          {cloudAi.rootCauseAnalysis.length > 0 && (
                            <ul className="list-disc list-inside text-slate-300">
                              {cloudAi.rootCauseAnalysis.map((r, i) => <li key={i}>{r}</li>)}
                            </ul>
                          )}
                          <p><strong>Trade-offs:</strong> {cloudAi.tradeOffExplanation}</p>
                        </div>
                      )}
                    </div>
                  )}

                  <div className="gosqr-panel p-4 space-y-2">
                    <div className="text-[10px] font-mono uppercase text-cyan-300">
                      Deterministic Root-Cause Analysis
                    </div>
                    {investigation.investigation.root_causes.map((r, i) => (
                      <div key={i} className="border-l-2 border-cyan-400 pl-2.5 py-1 bg-[#05070C]">
                        <span className="text-cyan-300 font-semibold">[{r.epistemic_status}]</span>{" "}
                        <span className="text-slate-200">{r.cause}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* RIGHT: Risk, Financial Exposure, Next Steps */}
                <div className="lg:col-span-3 gosqr-panel p-4 space-y-3">
                  <div className="text-[10px] font-mono uppercase text-amber-400">Impact & Exposure</div>
                  {investigation.impact_assessment.calculated_impacts.map((c, i) => (
                    <div key={i} className="flex justify-between border-b border-slate-800 pb-1">
                      <span className="text-slate-400">{c.metric_name}</span>
                      <strong className="text-white tabular-nums">{c.value.toLocaleString()} {c.unit}</strong>
                    </div>
                  ))}
                  {investigation.impact_assessment.hypothetical_scenarios.map((h, i) => (
                    <div key={i} className="flex justify-between text-amber-300">
                      <span>[Hypothetical] {h.metric_name}</span>
                      <strong className="tabular-nums">{h.value.toLocaleString()} {h.unit}</strong>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => setScreen("resolution")}
                    className="w-full rounded bg-amber-500 py-2 font-semibold text-slate-950 hover:bg-amber-400"
                  >
                    Compare Recovery Strategies →
                  </button>
                </div>
              </div>
            ) : (
              <div className="gosqr-panel p-6 text-xs text-slate-400">
                No investigation run yet. Click &quot;Run Investigation & Generate Strategies&quot; above.
              </div>
            )}
          </div>
        )}

        {/* ============================================================
            8. DYNAMIC RESOLUTION CENTER
           ============================================================ */}
        {screen === "resolution" && (
          <div className="gosqr-panel p-5 space-y-4">
            <div className="flex justify-between items-center">
              <div>
                <h2 className="text-base font-bold text-white">Dynamic Resolution Center</h2>
                <p className="text-xs text-slate-400">
                  Context-specific strategies generated from current enterprise constraints and supported action handlers.
                </p>
              </div>
              <button
                type="button"
                onClick={handleInvestigateAndPlan}
                disabled={busy}
                className="rounded bg-cyan-600 px-3.5 py-1.5 text-xs font-semibold text-white"
              >
                Recompute Strategies
              </button>
            </div>
            {recoveryPlan ? (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                {recoveryPlan.strategies.map((s) => {
                  const isRec = s.strategy_id === recoveryPlan.recommended_strategy_id;
                  return (
                    <div
                      key={s.strategy_id}
                      className={`gosqr-panel-elevated p-4 text-xs flex flex-col justify-between ${
                        isRec ? "border-emerald-500/50" : ""
                      }`}
                    >
                      <div className="space-y-2">
                        <div className="flex justify-between items-start gap-2">
                          <span className="font-bold text-white">{s.name}</span>
                          {isRec && (
                            <span className="rounded bg-emerald-500/20 px-2 py-0.5 text-[10px] font-bold text-emerald-300">
                              RECOMMENDED
                            </span>
                          )}
                        </div>
                        <p className="text-slate-400">{s.summary}</p>
                        <div className="grid grid-cols-2 gap-1.5 rounded bg-[#05070C] p-2 text-[11px] tabular-nums">
                          <div>Score: <strong className="text-cyan-300">{s.composite_score}/100</strong></div>
                          <div>Cost: <strong className="text-white">${s.financial_cost_usd.toLocaleString()}</strong></div>
                          <div>Continuity: <strong>{s.business_continuity_score}</strong></div>
                          <div>ETA: <strong>{s.recovery_time_minutes}m</strong></div>
                        </div>
                        <div className="text-[11px] text-slate-400">
                          Actions ({s.actions.length}): {s.actions.map((a) => a.title).join(" • ")}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleSubmitApproval(s.strategy_id)}
                        disabled={busy}
                        className="mt-4 w-full rounded bg-cyan-600 py-2 font-semibold text-white hover:bg-cyan-500"
                      >
                        Submit to Approval Center
                      </button>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="text-xs text-slate-400">Run investigation first to generate recovery strategies.</div>
            )}
          </div>
        )}

        {/* ============================================================
            9. APPROVAL CENTER
           ============================================================ */}
        {screen === "approvals" && (
          <div className="gosqr-panel p-5 space-y-4">
            <h2 className="text-base font-bold text-white">Human Approval Center (RBAC Enforced)</h2>
            {overview.approvals.length === 0 ? (
              <div className="text-xs text-slate-400">No approval requests in queue.</div>
            ) : (
              overview.approvals.map((a) => (
                <div key={a.approval_id} className="gosqr-panel-elevated p-4 text-xs flex flex-wrap justify-between items-center gap-3">
                  <div>
                    <div className="font-semibold text-white">
                      {a.approval_id} • Strategy: {a.strategy_id}
                    </div>
                    <div className="text-slate-400 mt-0.5">
                      Risk: <strong className="text-amber-300 uppercase">{a.risk_tier}</strong> • Status:{" "}
                      <strong className="text-cyan-300">{a.status}</strong>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {a.status === "pending_approval" && (
                      <>
                        <button
                          type="button"
                          onClick={() => handleDecideApproval(a.approval_id, "approved")}
                          className="rounded bg-emerald-600 px-3 py-1.5 font-semibold text-white"
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDecideApproval(a.approval_id, "changes_requested")}
                          className="rounded border border-amber-500/40 bg-amber-500/15 px-3 py-1.5 font-semibold text-amber-200"
                        >
                          Request Changes
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDecideApproval(a.approval_id, "rejected")}
                          className="rounded bg-rose-600 px-3 py-1.5 font-semibold text-white"
                        >
                          Reject
                        </button>
                      </>
                    )}
                    {a.status === "approved" && (
                      <button
                        type="button"
                        onClick={() => handleExecuteAndVerify(a.approval_id)}
                        className="rounded bg-cyan-600 px-4 py-1.5 font-semibold text-white"
                      >
                        Execute in Simulator & Verify
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* ============================================================
            10. EXECUTION CENTER
           ============================================================ */}
        {screen === "execution" && (
          <div className="gosqr-panel p-5 space-y-4">
            <h2 className="text-base font-bold text-white">Controlled Execution Center</h2>
            {overview.approvals.filter((a) => a.status === "approved").map((a) => (
              <div key={a.approval_id} className="rounded border border-cyan-500/35 bg-[#05070C] p-3 text-xs flex justify-between items-center">
                <span>Approved Plan Ready: <strong>{a.approval_id}</strong> ({a.strategy_id})</span>
                <button
                  type="button"
                  onClick={() => handleExecuteAndVerify(a.approval_id)}
                  className="rounded bg-emerald-600 px-4 py-1.5 font-semibold text-white"
                >
                  Execute Approved Actions
                </button>
              </div>
            ))}
            <DataTable rows={actions} />
          </div>
        )}

        {/* ============================================================
            11. VERIFICATION & RECOVERY
           ============================================================ */}
        {screen === "verification" && (
          <div className="gosqr-panel p-5 space-y-4">
            <h2 className="text-base font-bold text-white">Independent Verification & Recovery Report</h2>
            {latestVerification ? (
              <div className="space-y-4 text-xs">
                <div className="rounded border border-emerald-500/40 bg-emerald-500/10 p-3 flex justify-between">
                  <strong className="text-emerald-200 uppercase">
                    Overall Status: {latestVerification.overall_status}
                  </strong>
                  <span className="text-slate-300">
                    Completed: {latestVerification.actions_completed.length} • Failed: {latestVerification.actions_failed.length}
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="gosqr-panel-elevated p-4 space-y-1.5">
                    <div className="font-semibold text-cyan-300 mb-2">Before vs After State</div>
                    {Object.keys(latestVerification.after_metrics).map((k) => (
                      <div key={k} className="flex justify-between border-b border-slate-800 pb-1 tabular-nums">
                        <span className="text-slate-400">{k}</span>
                        <span>
                          {latestVerification.before_metrics[k]} →{" "}
                          <strong className="text-emerald-300">{latestVerification.after_metrics[k]}</strong>
                        </span>
                      </div>
                    ))}
                  </div>
                  <div className="gosqr-panel-elevated p-4 space-y-1.5">
                    <div className="font-semibold text-cyan-300 mb-2">Independent Verification Checks</div>
                    {latestVerification.checks.map((c, i) => (
                      <div key={i} className="flex justify-between">
                        <span className={c.passed ? "text-emerald-300" : "text-rose-300"}>
                          {c.passed ? "✓" : "✗"} {c.check}
                        </span>
                        <span className="text-slate-400">{c.observed}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <div className="text-xs text-slate-400">Execute an approved recovery plan to view verification results.</div>
            )}
          </div>
        )}

        {/* ============================================================
            12. HYBRID AI DIAGNOSTICS
           ============================================================ */}
        {screen === "diagnostics" && <HybridDiagnosticsPanel />}

        {/* ============================================================
            13. DEPARTMENTS
           ============================================================ */}
        {screen === "departments" && (
          <div className="gosqr-panel p-5 space-y-4">
            <h2 className="text-base font-bold text-white">5 Primary Enterprise Departments</h2>
            <div className="flex flex-wrap gap-2">
              {primaryDepts.map((d) => (
                <button
                  key={d.department_id}
                  type="button"
                  onClick={() => setSelectedDept(d.domain as typeof selectedDept)}
                  className={`rounded px-3 py-1.5 text-xs font-medium ${
                    selectedDept === d.domain
                      ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
                      : "bg-[#090E17] text-slate-400 border border-slate-800"
                  }`}
                >
                  {d.name} ({d.lead_name})
                </button>
              ))}
            </div>
            {selectedDept === "infrastructure" && <DataTable rows={[...datacenters, ...gpus]} />}
            {selectedDept === "finance" && <DataTable rows={finance} />}
            {selectedDept === "procurement" && <DataTable rows={pos} />}
            {selectedDept === "research_development" && <DataTable rows={workloads} />}
            {selectedDept === "customer_operations" && <DataTable rows={slas} />}
          </div>
        )}

        {/* ============================================================
            14. ACTIVITY & AUDIT LOGS
           ============================================================ */}
        {screen === "logs" && (
          <div className="gosqr-panel p-5 space-y-3">
            <h2 className="text-base font-bold text-white">Activity & Immutable Audit Logs</h2>
            <DataTable rows={auditLogs} />
          </div>
        )}

        {/* ============================================================
            15. SETTINGS
           ============================================================ */}
        {screen === "settings" && (
          <div className="gosqr-panel p-5 space-y-4 text-xs">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <Settings className="h-4 w-4 text-cyan-400" /> Workspace & Security Settings
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="gosqr-panel-elevated p-4 space-y-2">
                <div className="font-semibold text-white">Cloud Firestore Sync</div>
                <p className="text-slate-400">Persist current workspace and 5 core departments to Firestore.</p>
                <button
                  type="button"
                  onClick={async () => {
                    const res = await syncCompanyToFirestore({
                      companyId: overview.company.company_id,
                      companyName: overview.company.name,
                      industry: overview.company.industry,
                      isSample: overview.company.is_sample,
                      departments: primaryDepts,
                    });
                    setFirestoreStatus(res.reason);
                  }}
                  className="rounded bg-cyan-600 px-3.5 py-1.5 font-semibold text-white"
                >
                  Sync to Firestore
                </button>
                <div className="text-cyan-300">{firestoreStatus}</div>
              </div>
              <div className="gosqr-panel-elevated p-4 space-y-2">
                <div className="font-semibold text-white">Sample Baseline Control</div>
                <p className="text-slate-400">Restore Nexus Technologies to its deterministic initial state.</p>
                <button
                  type="button"
                  onClick={() => handleSimControl("reset")}
                  className="rounded border border-amber-500/40 bg-amber-500/15 px-3.5 py-1.5 font-semibold text-amber-200"
                >
                  Reset Nexus Technologies Baseline
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

function CircularGauge({ pct, label, color }: { pct: number; label: string; color: string }) {
  const r = 24;
  const circ = 2 * Math.PI * r;
  const offset = circ - (Math.max(0, Math.min(100, pct)) / 100) * circ;
  return (
    <div className="relative h-16 w-16 shrink-0 flex items-center justify-center">
      <svg viewBox="0 0 64 64" className="h-16 w-16 -rotate-90">
        <circle cx="32" cy="32" r={r} fill="none" stroke="rgba(30,41,59,0.8)" strokeWidth="5" />
        <circle
          cx="32"
          cy="32"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="5"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          strokeLinecap="round"
        />
      </svg>
      <div className="absolute text-center">
        <div className="text-xs font-bold text-white tabular-nums">{pct}%</div>
        <div className="text-[8px] font-mono text-slate-400">{label}</div>
      </div>
    </div>
  );
}

function ProgressBar({ label, pct, alert }: { label: string; pct: number; alert?: boolean }) {
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-[10px]">
        <span className="text-slate-300 truncate">{label}</span>
        <span className={alert ? "text-amber-400 font-semibold tabular-nums" : "text-cyan-300 font-semibold tabular-nums"}>
          {pct}%
        </span>
      </div>
      <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
        <div
          className={`h-1.5 ${alert ? "bg-amber-500" : "bg-cyan-400"}`}
          style={{ width: `${Math.max(4, Math.min(100, pct))}%` }}
        />
      </div>
    </div>
  );
}

function InferenceBadge({ badge, label }: { badge: "ON-DEVICE" | "CLOUD" | "UNAVAILABLE"; label?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-bold border ${
        badge === "ON-DEVICE"
          ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/40"
          : badge === "CLOUD"
          ? "bg-indigo-500/15 text-indigo-300 border-indigo-500/40"
          : "bg-amber-500/15 text-amber-300 border-amber-500/40"
      }`}
    >
      {badge === "ON-DEVICE" && <Cpu className="h-3 w-3" />}
      {badge === "CLOUD" && <Cloud className="h-3 w-3" />}
      {label ? `${label}: ${badge}` : badge}
    </span>
  );
}

function DataTable({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows.length) {
    return <div className="text-xs text-slate-500">No records in this collection.</div>;
  }
  const cols = Object.keys(rows[0])
    .filter((k) => k !== "provenance" && k !== "company_id")
    .slice(0, 6);
  return (
    <div className="overflow-x-auto rounded border border-slate-800">
      <table className="w-full text-left text-xs">
        <thead className="bg-[#05070C] text-slate-400">
          <tr>
            {cols.map((c) => (
              <th key={c} className="px-3 py-2 font-medium">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/80 bg-[#090E17]">
          {rows.map((r, i) => (
            <tr key={i}>
              {cols.map((c) => (
                <td key={c} className="px-3 py-2 text-slate-200 max-w-xs truncate">
                  {typeof r[c] === "object" ? JSON.stringify(r[c]) : String(r[c] ?? "")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
