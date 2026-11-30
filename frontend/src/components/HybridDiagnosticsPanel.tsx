"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Cloud, AlertTriangle, Download, ShieldCheck, Globe } from "lucide-react";
import {
  checkChromeAndHybridReadiness,
  initializeHybridDeviceModel,
  runHybridDiagnosticsSuite,
  type ChromeReadinessReport,
  type DiagnosticCheckResult,
} from "@/lib/hybrid-ai";

export function HybridDiagnosticsPanel() {
  const [readiness, setReadiness] = useState<ChromeReadinessReport | null>(null);
  const [downloadPct, setDownloadPct] = useState<number>(0);
  const [initMessage, setInitMessage] = useState<string | null>(null);
  const [checks, setChecks] = useState<DiagnosticCheckResult[]>([]);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    checkChromeAndHybridReadiness().then(setReadiness);
  }, []);

  async function handleInitDeviceModel() {
    setInitMessage("Initializing on-device model via Firebase AI Logic...");
    setDownloadPct(5);
    const res = await initializeHybridDeviceModel((pct) => setDownloadPct(pct));
    setInitMessage(res.detail);
    const updated = await checkChromeAndHybridReadiness();
    setReadiness(updated);
  }

  async function handleRunDiagnostics() {
    setRunning(true);
    setDownloadPct(0);
    const results = await runHybridDiagnosticsSuite((pct) => setDownloadPct(pct));
    setChecks(results);
    const updated = await checkChromeAndHybridReadiness();
    setReadiness(updated);
    setRunning(false);
  }

  return (
    <div className="space-y-6">
      <div className="cmd-panel rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <Globe className="h-5 w-5 text-cyan-400" />
              Hybrid AI Diagnostics & Chrome Readiness
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Verifies official Firebase AI Logic SDK (`PREFER_ON_DEVICE`, `ONLY_ON_DEVICE`, `ONLY_IN_CLOUD`),
              `initializeDeviceModel()`, and App Check connectivity.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={handleInitDeviceModel}
              className="flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3.5 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25"
            >
              <Download className="h-3.5 w-3.5" /> Initialize On-Device Model
            </button>
            <button
              type="button"
              onClick={handleRunDiagnostics}
              disabled={running}
              className="flex items-center gap-1.5 rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500 disabled:opacity-50"
            >
              {running ? "Running 6 Diagnostics..." : "Run All 6 Hybrid AI Tests"}
            </button>
          </div>
        </div>

        {downloadPct > 0 && (
          <div className="space-y-1">
            <div className="flex justify-between text-xs text-slate-300">
              <span>On-Device Model Initialization / Download Progress</span>
              <span>{downloadPct}%</span>
            </div>
            <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
              <div
                className="h-2 bg-cyan-400 transition-all duration-300"
                style={{ width: `${downloadPct}%` }}
              />
            </div>
          </div>
        )}

        {initMessage && (
          <div className="rounded-lg border border-slate-700 bg-slate-950 p-3 text-xs text-slate-200">
            {initMessage}
          </div>
        )}

        {readiness && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
              <div className="text-slate-400">Chrome Desktop Version</div>
              <div className="font-semibold text-white mt-1">
                {readiness.isChromeDesktop
                  ? `Chrome ${readiness.chromeVersion} (${readiness.supportedChromeVersion ? "Supported >= 138" : "Upgrade to >= 138"})`
                  : "Non-Chrome / Unsupported UA"}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
              <div className="text-slate-400">On-Device Prompt API & Storage</div>
              <div className="font-semibold text-white mt-1">
                Status: {readiness.localModelAvailability} • Free:{" "}
                {readiness.storageAvailableGb !== null ? `${readiness.storageAvailableGb} GB` : "Unknown"}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950 p-3">
              <div className="text-slate-400 flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" /> Firebase AI & App Check
              </div>
              <div className="font-semibold text-white mt-1 truncate" title={readiness.appCheckDetail}>
                {readiness.appCheckDetail}
              </div>
            </div>
          </div>
        )}
      </div>

      {checks.length > 0 && (
        <div className="cmd-panel rounded-xl p-5 space-y-3">
          <h3 className="text-sm font-bold text-white">6-Point Diagnostic Results</h3>
          <div className="space-y-2">
            {checks.map((c) => (
              <div
                key={c.name}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs"
              >
                <div className="flex items-center gap-2">
                  {c.passed ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0" />
                  )}
                  <div>
                    <div className="font-semibold text-white">{c.name}</div>
                    <div className="text-slate-400 mt-0.5">{c.detail}</div>
                  </div>
                </div>
                <span
                  className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-bold ${
                    c.badge === "ON-DEVICE"
                      ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                      : c.badge === "CLOUD"
                      ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/30"
                      : "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                  }`}
                >
                  {c.badge === "ON-DEVICE" && <Cpu className="h-3 w-3" />}
                  {c.badge === "CLOUD" && <Cloud className="h-3 w-3" />}
                  {c.badge}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="cmd-panel rounded-xl p-5 text-xs space-y-2 text-slate-300">
        <h3 className="text-sm font-bold text-white">Preparing Chrome Desktop for On-Device AI</h3>
        <ol className="list-decimal list-inside space-y-1 text-slate-400">
          <li>Use Chrome Desktop v138+ with at least 22 GB free local storage for Gemini Nano weights.</li>
          <li>Open <code>chrome://flags/#optimization-guide-on-device-model</code> and set to <strong>Enabled BypassPerfRequirement</strong>.</li>
          <li>Open <code>chrome://flags/#prompt-api-for-gemini-nano</code> and set to <strong>Enabled</strong>, then relaunch Chrome.</li>
          <li>Click <strong>Initialize On-Device Model</strong> above (must follow a user gesture) to trigger model download.</li>
          <li>In Firebase Console (`grosqr-ai`), enable <strong>Firebase AI Logic</strong> (Gemini Developer API) and <strong>App Check</strong> (reCAPTCHA Enterprise + debug token for localhost).</li>
        </ol>
      </div>
    </div>
  );
}
