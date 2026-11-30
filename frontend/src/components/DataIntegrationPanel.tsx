"use client";

import React, { useState } from "react";
import { Upload, CheckCircle2, AlertTriangle, FileSpreadsheet, Radio, Plug } from "lucide-react";
import { apiFetch, type ActorHeaders } from "@/lib/api";

interface PreviewResult {
  file_name: string;
  file_format: string;
  target_collection: string;
  detected_columns: string[];
  suggested_mapping: Record<string, string>;
  total_rows: number;
  valid_rows: number;
  duplicate_rows: number;
  error_rows: number;
  errors: string[];
  preview_rows: Record<string, unknown>[];
  valid_records: Record<string, unknown>[];
}

export function DataIntegrationPanel({
  companyId,
  actor,
  onCommitted,
}: {
  companyId: string;
  actor: ActorHeaders;
  onCommitted?: () => void;
}) {
  const [tab, setTab] = useState<"file" | "api" | "live">("file");
  const [targetCollection, setTargetCollection] = useState("finance_records");
  const [preview, setPreview] = useState<PreviewResult | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [progress, setProgress] = useState<number>(0);

  // Live event state
  const [liveDept, setLiveDept] = useState("infrastructure");
  const [liveType, setLiveType] = useState("Substation Voltage Dip");
  const [liveEntity, setLiveEntity] = useState("dc-austin-1");
  const [liveDesc, setLiveDesc] = useState("Telemetry alert: transient voltage fluctuation on PDU-A1.");

  async function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setErrorMsg(null);
    setStatusMsg(null);
    setProgress(35);

    const buffer = await file.arrayBuffer();
    const bytes = new Uint8Array(buffer);
    let binary = "";
    for (let i = 0; i < bytes.length; i += 1) {
      binary += String.fromCharCode(bytes[i]);
    }
    const content_base64 = btoa(binary);

    try {
      const res = await apiFetch<PreviewResult>(
        `/api/v1/companies/${companyId}/ingestion/preview`,
        {
          method: "POST",
          body: JSON.stringify({
            file_name: file.name,
            content_base64,
            target_collection: targetCollection,
          }),
        },
        actor
      );
      setPreview(res);
      setProgress(70);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to parse file");
      setProgress(0);
    }
  }

  async function handleSampleCsvPreview() {
    setErrorMsg(null);
    setStatusMsg(null);
    setProgress(40);
    const sampleCsv = [
      "record_id,category,monthly_budget_usd,actual_spend_usd,contingency_reserve_usd",
      "fin-cloud-backup,Disaster Recovery & Failover,85000,61000,25000",
      "fin-infra-ops,Duplicate Infra Entry,1000,900,0",
      "fin-missing-cat,,1000,900,0",
    ].join("\n");
    const content_base64 = btoa(sampleCsv);
    try {
      const res = await apiFetch<PreviewResult>(
        `/api/v1/companies/${companyId}/ingestion/preview`,
        {
          method: "POST",
          body: JSON.stringify({
            file_name: "sample_finance_upload.csv",
            content_base64,
            target_collection: "finance_records",
          }),
        },
        actor
      );
      setTargetCollection("finance_records");
      setPreview(res);
      setProgress(75);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Preview failed");
      setProgress(0);
    }
  }

  async function handleCommit() {
    if (!preview) return;
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/ingestion/commit`,
        {
          method: "POST",
          body: JSON.stringify({
            file_name: preview.file_name,
            file_format: preview.file_format,
            target_collection: preview.target_collection,
            records: preview.valid_records,
            total_rows: preview.total_rows,
            duplicate_rows: preview.duplicate_rows,
            errors: preview.errors,
          }),
        },
        actor
      );
      setProgress(100);
      setStatusMsg(
        `Committed ${preview.valid_rows} valid record(s) to ${preview.target_collection} (${preview.duplicate_rows} duplicate skipped, ${preview.error_rows} error skipped).`
      );
      setPreview(null);
      onCommitted?.();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Commit failed");
    }
  }

  async function handleLiveEventSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch(
        `/api/v1/companies/${companyId}/ingestion/live-event`,
        {
          method: "POST",
          body: JSON.stringify({
            department: liveDept,
            event_type: liveType,
            severity: "medium",
            entity_id: liveEntity,
            description: liveDesc,
          }),
        },
        actor
      );
      setStatusMsg(`Live operational event '${liveType}' ingested and logged.`);
      onCommitted?.();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Live event ingestion failed");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-3">
        <button
          type="button"
          onClick={() => setTab("file")}
          className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
            tab === "file"
              ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
              : "bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800"
          }`}
        >
          <FileSpreadsheet className="h-4 w-4" /> File Uploads (CSV / XLSX / JSON)
        </button>
        <button
          type="button"
          onClick={() => setTab("api")}
          className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
            tab === "api"
              ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
              : "bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800"
          }`}
        >
          <Plug className="h-4 w-4" /> Authorised API Integrations
        </button>
        <button
          type="button"
          onClick={() => setTab("live")}
          className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
            tab === "live"
              ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
              : "bg-slate-900 text-slate-400 hover:text-slate-200 border border-slate-800"
          }`}
        >
          <Radio className="h-4 w-4" /> Live Event Ingestion
        </button>
      </div>

      {statusMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-300">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {tab === "file" && (
        <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <label className="block text-xs font-medium uppercase tracking-wider text-slate-400 mb-1">
                Target Enterprise Collection
              </label>
              <select
                value={targetCollection}
                onChange={(e) => setTargetCollection(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              >
                <option value="finance_records">Finance Records</option>
                <option value="datacenters">Data Centers</option>
                <option value="gpu_inventory">GPU Inventory</option>
                <option value="workloads">AI & Customer Workloads</option>
                <option value="purchase_orders">Purchase Orders</option>
                <option value="customers">Customers</option>
                <option value="security_policies">Security Policies</option>
              </select>
            </div>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={handleSampleCsvPreview}
                className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
              >
                Load Validated Sample CSV
              </button>
              <label className="flex cursor-pointer items-center gap-2 rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500">
                <Upload className="h-4 w-4" />
                <span>Upload CSV / XLSX / JSON</span>
                <input
                  type="file"
                  accept=".csv,.xlsx,.json"
                  onChange={handleFileSelect}
                  className="hidden"
                />
              </label>
            </div>
          </div>

          {progress > 0 && (
            <div className="w-full rounded-full bg-slate-800 h-2 overflow-hidden">
              <div
                className="bg-cyan-500 h-2 transition-all duration-300"
                style={{ width: `${progress}%` }}
              />
            </div>
          )}

          {preview && (
            <div className="space-y-3 rounded-lg border border-slate-800 bg-slate-950/80 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="text-sm font-semibold text-slate-100">
                    Schema & Validation Preview: {preview.file_name} ({preview.file_format.toUpperCase()})
                  </h4>
                  <p className="text-xs text-slate-400">
                    Detected columns: {preview.detected_columns.join(", ")}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleCommit}
                  disabled={preview.valid_rows === 0}
                  className="rounded-lg bg-emerald-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
                >
                  Commit {preview.valid_rows} Valid Row(s)
                </button>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                <div className="rounded bg-slate-900 p-2 border border-slate-800">
                  <span className="text-slate-400">Total Rows:</span>{" "}
                  <strong className="text-slate-100">{preview.total_rows}</strong>
                </div>
                <div className="rounded bg-emerald-950/40 p-2 border border-emerald-500/30">
                  <span className="text-emerald-300">Valid:</span>{" "}
                  <strong className="text-emerald-200">{preview.valid_rows}</strong>
                </div>
                <div className="rounded bg-amber-950/40 p-2 border border-amber-500/30">
                  <span className="text-amber-300">Duplicates Skipped:</span>{" "}
                  <strong className="text-amber-200">{preview.duplicate_rows}</strong>
                </div>
                <div className="rounded bg-rose-950/40 p-2 border border-rose-500/30">
                  <span className="text-rose-300">Validation Errors:</span>{" "}
                  <strong className="text-rose-200">{preview.error_rows}</strong>
                </div>
              </div>

              {preview.errors.length > 0 && (
                <div className="rounded border border-rose-500/30 bg-rose-950/20 p-2 text-xs text-rose-300">
                  {preview.errors.map((err, i) => (
                    <div key={i}>• {err}</div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {tab === "api" && (
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 space-y-3">
          <h4 className="text-sm font-semibold text-slate-100">
            Authorised Enterprise API Connectors (Least-Privilege OAuth2 / Vault)
          </h4>
          <p className="text-xs text-slate-400">
            Connectors are scoped to single-tenant company IDs and never expose credentials to client code.
          </p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            {[
              { name: "ERP Finance Ledger", scope: "finance_records:read", status: "Connected (Simulated)" },
              { name: "DCIM Power Telemetry", scope: "datacenters:read", status: "Connected (Simulated)" },
              { name: "Zero-Trust IAM Stream", scope: "security_policies:read", status: "Connected (Simulated)" },
            ].map((c) => (
              <div key={c.name} className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                <div className="font-semibold text-slate-200">{c.name}</div>
                <div className="text-slate-400 mt-1">Scope: {c.scope}</div>
                <div className="mt-2 inline-block rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                  {c.status}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "live" && (
        <form
          onSubmit={handleLiveEventSubmit}
          className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 space-y-3"
        >
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Department</label>
              <select
                value={liveDept}
                onChange={(e) => setLiveDept(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              >
                <option value="infrastructure">Infrastructure</option>
                <option value="procurement">Procurement</option>
                <option value="finance">Finance</option>
                <option value="research_development">AI Research</option>
                <option value="customer_operations">Customer Operations</option>
                <option value="security_compliance">Security & Compliance</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Event Type</label>
              <input
                value={liveType}
                onChange={(e) => setLiveType(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">Target Entity ID</label>
              <input
                value={liveEntity}
                onChange={(e) => setLiveEntity(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Event Description</label>
            <input
              value={liveDesc}
              onChange={(e) => setLiveDesc(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
          <button
            type="submit"
            className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500"
          >
            Ingest Live Event
          </button>
        </form>
      )}
    </div>
  );
}
