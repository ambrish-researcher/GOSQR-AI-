"use client";

import React, { useState } from "react";
import { Building2, Sparkles, ArrowRight, CheckCircle2, ShieldCheck, Database, Cpu } from "lucide-react";
import { apiFetch, type ActorHeaders } from "@/lib/api";
import { DataIntegrationPanel } from "./DataIntegrationPanel";

const CORE_DEPARTMENTS = [
  { id: "finance", label: "Finance", primary: true },
  { id: "infrastructure", label: "Infrastructure", primary: true },
  { id: "procurement", label: "Procurement", primary: true },
  { id: "research_development", label: "AI Research", primary: true },
  { id: "customer_operations", label: "Customer Operations", primary: true },
];

export function OnboardingFlow({
  actor,
  onComplete,
}: {
  actor: ActorHeaders;
  onComplete: (companyId: string) => void;
}) {
  const [step, setStep] = useState<1 | 2 | 3 | 4 | 5>(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdCompanyId, setCreatedCompanyId] = useState<string | null>(null);

  const [name, setName] = useState("Vanguard Compute Corp");
  const [industry, setIndustry] = useState("Enterprise Cloud & AI Systems");
  const [size, setSize] = useState("500-1,000 employees");
  const [locations, setLocations] = useState("Austin, TX; Frankfurt, DE");
  const [adminName, setAdminName] = useState("Alex Morgan");
  const [adminEmail, setAdminEmail] = useState("alex.morgan@vanguard.example");
  const [selectedDepts, setSelectedDepts] = useState<string[]>(
    CORE_DEPARTMENTS.map((d) => d.id)
  );

  function toggleDept(id: string) {
    setSelectedDepts((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    );
  }

  async function handleExploreSample() {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ company: { company_id: string } }>(
        "/api/v1/companies/seed-nexus",
        { method: "POST" },
        actor
      );
      onComplete(res.company.company_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Nexus Technologies");
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateProfile(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ company: { company_id: string } }>(
        "/api/v1/companies",
        {
          method: "POST",
          body: JSON.stringify({
            name,
            industry,
            size,
            locations: locations.split(";").map((s) => s.trim()).filter(Boolean),
            admin_name: adminName,
            admin_email: adminEmail,
            departments: selectedDepts,
          }),
        },
        actor
      );
      setCreatedCompanyId(res.company.company_id);
      setStep(3);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create company workspace");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-6">
      <div className="w-full max-w-4xl cmd-panel rounded-2xl p-8">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-cyan-500/20 pb-4 mb-6">
          <div>
            <div className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-widest text-cyan-400">
              <Cpu className="h-3.5 w-3.5" /> GOSQR AI • WORKSPACE ONBOARDING (STEP {step} OF 5)
            </div>
            <h1 className="text-xl font-bold text-white mt-1">
              {step === 1 && "Select or Initialize Enterprise Workspace"}
              {step === 2 && "Company Profile & Core Departments"}
              {step === 3 && "Data Integration Center"}
              {step === 4 && "Department Readiness & RBAC"}
              {step === 5 && "Enterprise Intelligence Setup Complete"}
            </h1>
          </div>
          <div className="flex gap-1.5">
            {[1, 2, 3, 4, 5].map((s) => (
              <div
                key={s}
                className={`h-1.5 w-8 rounded-full transition ${
                  s <= step ? "bg-cyan-400" : "bg-slate-800"
                }`}
              />
            ))}
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
            {error}
          </div>
        )}

        {step === 1 && (
          <div className="space-y-6">
            <p className="text-sm text-slate-300 leading-relaxed">
              Connect your enterprise topology across Finance, Infrastructure, Procurement, AI
              Research, and Customer Operations. Every insight is backed by stored dependencies,
              deterministic Python constraints, and Firebase AI Logic hybrid inference.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <button
                type="button"
                disabled={loading}
                onClick={handleExploreSample}
                className="flex flex-col items-start gap-3 rounded-xl border border-cyan-500/40 bg-cyan-500/10 p-6 text-left hover:bg-cyan-500/20 transition disabled:opacity-50"
              >
                <Sparkles className="h-6 w-6 text-cyan-400" />
                <div>
                  <div className="text-base font-semibold text-white">
                    {loading ? "Loading Nexus Technologies..." : "Explore Sample Company (Nexus Technologies)"}
                  </div>
                  <p className="text-xs text-slate-300 mt-1">
                    Launch the preloaded deterministic synthetic enterprise across all 5 core
                    departments and run the 3-minute flagship crisis demonstration.
                  </p>
                </div>
              </button>

              <button
                type="button"
                onClick={() => setStep(2)}
                className="flex flex-col items-start gap-3 rounded-xl border border-slate-700 bg-slate-950/60 p-6 text-left hover:border-cyan-500/40 transition"
              >
                <Building2 className="h-6 w-6 text-indigo-400" />
                <div>
                  <div className="text-base font-semibold text-white">Create Company Workspace</div>
                  <p className="text-xs text-slate-400 mt-1">
                    Configure a new tenant-isolated workspace and ingest CSV or JSON company records.
                  </p>
                </div>
              </button>
            </div>
          </div>
        )}

        {step === 2 && (
          <form onSubmit={handleCreateProfile} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-[11px] uppercase text-slate-400 mb-1">Company Name</label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] uppercase text-slate-400 mb-1">Industry</label>
                <input
                  required
                  value={industry}
                  onChange={(e) => setIndustry(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] uppercase text-slate-400 mb-1">Company Size</label>
                <input
                  value={size}
                  onChange={(e) => setSize(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] uppercase text-slate-400 mb-1">Locations (; separated)</label>
                <input
                  value={locations}
                  onChange={(e) => setLocations(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] uppercase text-slate-400 mb-1">Administrator Name</label>
                <input
                  required
                  value={adminName}
                  onChange={(e) => setAdminName(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] uppercase text-slate-400 mb-1">Administrator Email</label>
                <input
                  required
                  type="email"
                  value={adminEmail}
                  onChange={(e) => setAdminEmail(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
            </div>

            <div>
              <label className="block text-[11px] uppercase text-slate-400 mb-2">
                Core Implemented Departments
              </label>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
                {CORE_DEPARTMENTS.map((d) => (
                  <label
                    key={d.id}
                    className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={selectedDepts.includes(d.id)}
                      onChange={() => toggleDept(d.id)}
                    />
                    <span>{d.label}</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="flex justify-between pt-2">
              <button
                type="button"
                onClick={() => setStep(1)}
                className="rounded-lg border border-slate-700 px-4 py-2 text-xs text-slate-300"
              >
                Back
              </button>
              <button
                type="submit"
                disabled={loading}
                className="flex items-center gap-2 rounded-lg bg-cyan-600 px-5 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
              >
                {loading ? "Creating..." : "Continue to Data Integration"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </form>
        )}

        {step === 3 && createdCompanyId && (
          <div className="space-y-6">
            <DataIntegrationPanel companyId={createdCompanyId} actor={actor} />
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setStep(4)}
                className="flex items-center gap-2 rounded-lg bg-cyan-600 px-5 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
              >
                Continue to Department Readiness <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {CORE_DEPARTMENTS.map((d) => {
                const active = selectedDepts.includes(d.id);
                return (
                  <div
                    key={d.id}
                    className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-slate-100">{d.label}</div>
                      <div className="text-slate-400">RBAC: company_admin, dept_manager, analyst</div>
                    </div>
                    <span
                      className={`rounded px-2 py-0.5 font-medium ${
                        active ? "bg-emerald-500/15 text-emerald-300" : "bg-slate-800 text-slate-400"
                      }`}
                    >
                      {active ? "Configured" : "Pending"}
                    </span>
                  </div>
                );
              })}
            </div>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setStep(5)}
                className="flex items-center gap-2 rounded-lg bg-cyan-600 px-5 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
              >
                Initialize Intelligence Graph <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {step === 5 && createdCompanyId && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4">
                <CheckCircle2 className="h-5 w-5 text-emerald-400 mb-2" />
                <div className="font-semibold text-white">Company Schema Validated</div>
                <p className="text-slate-300 mt-1">Zero fabricated values; missing fields flagged explicitly.</p>
              </div>
              <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-4">
                <Database className="h-5 w-5 text-cyan-400 mb-2" />
                <div className="font-semibold text-white">Dependency Graph Ready</div>
                <p className="text-slate-300 mt-1">{selectedDepts.length} core departments connected.</p>
              </div>
              <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/10 p-4">
                <ShieldCheck className="h-5 w-5 text-indigo-400 mb-2" />
                <div className="font-semibold text-white">Tenant Isolation Active</div>
                <p className="text-slate-300 mt-1">Bound to <code>{createdCompanyId}</code>.</p>
              </div>
            </div>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => onComplete(createdCompanyId)}
                className="flex items-center gap-2 rounded-lg bg-emerald-600 px-6 py-2.5 text-xs font-semibold text-white hover:bg-emerald-500"
              >
                Enter Enterprise Command Center <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
