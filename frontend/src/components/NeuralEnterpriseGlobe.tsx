"use client";

import React, { useState } from "react";
import { ArrowRight, Send, Sparkles } from "lucide-react";
import type { GraphEdge, GraphNode } from "./EnterpriseGraph";

const GLOBE_NODES: Array<{
  id: string;
  label: string;
  dept: string;
  cx: number;
  cy: number;
}> = [
  { id: "sup-apex-silicon", label: "Apex Silicon", dept: "Procurement", cx: 215, cy: 112 },
  { id: "po-gpu-2026-884", label: "PO-2026-884", dept: "Procurement", cx: 270, cy: 76 },
  { id: "dc-austin-1", label: "Austin DC-1", dept: "Infrastructure", cx: 195, cy: 192 },
  { id: "gpu-pool-dc1-h100", label: "H100 Pool", dept: "Infrastructure", cx: 315, cy: 155 },
  { id: "wl-rnd-foundation-v4", label: "Nexus-Core v4", dept: "AI Research", cx: 412, cy: 118 },
  { id: "wl-meridian-fraud-inf", label: "Meridian Fraud", dept: "Customer Ops", cx: 432, cy: 192 },
  { id: "sla-meridian-01", label: "Meridian SLA", dept: "Customer Ops", cx: 375, cy: 252 },
  { id: "fin-infra-ops", label: "Finance Ledger", dept: "Finance", cx: 255, cy: 256 },
];

export function NeuralEnterpriseGlobe({
  companyName,
  nodes,
  edges,
  affectedEntityIds,
  openIncidents,
  slaExposureUsd,
  affectedDepartments,
  situationSummary,
  lastUpdated,
  selectedNodeId,
  onSelectNode,
  onOpenInvestigation,
  onDispatchProblem,
}: {
  companyName: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  affectedEntityIds: string[];
  openIncidents: number;
  slaExposureUsd: number;
  affectedDepartments: string[];
  situationSummary: string;
  lastUpdated: string;
  selectedNodeId: string;
  onSelectNode: (nodeId: string) => void;
  onOpenInvestigation: () => void;
  onDispatchProblem: (promptText: string) => void;
}) {
  const [quickPrompt, setQuickPrompt] = useState("");
  const affectedSet = new Set(affectedEntityIds);
  const hasCrisis = openIncidents > 0;

  function handleDispatch(e: React.FormEvent) {
    e.preventDefault();
    if (!quickPrompt.trim()) return;
    onDispatchProblem(quickPrompt.trim());
    setQuickPrompt("");
  }

  return (
    <div className="gosqr-panel flex flex-col justify-between overflow-hidden">
      {/* Top telemetry header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 px-4 py-2 text-[11px] text-slate-400">
        <div className="flex items-center gap-3">
          <span className="font-mono uppercase tracking-wider text-cyan-300">
            WORKSPACE // {companyName.toUpperCase()}
          </span>
          <span className="hidden sm:inline text-slate-500">
            NODES: {nodes.length} • EDGES: {edges.length}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded px-2 py-0.5 text-[10px] font-semibold ${
              hasCrisis
                ? "bg-amber-500/15 text-amber-300 border border-amber-500/35"
                : "bg-cyan-500/10 text-cyan-300 border border-cyan-500/30"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                hasCrisis ? "bg-amber-400" : "bg-cyan-400"
              }`}
            />
            {hasCrisis ? `${openIncidents} ACTIVE SIGNAL(S)` : "MONITORING NOMINAL"}
          </span>
        </div>
      </div>

      {/* Central Luminous Neural Sphere */}
      <div className="relative flex flex-col items-center justify-center px-4 pt-3 pb-2 bg-[#060A12]">
        <svg
          viewBox="0 0 640 310"
          className="w-full max-w-[660px] h-[250px] md:h-[285px] select-none"
          role="img"
          aria-label="GOSQR Enterprise Neural Intelligence Globe"
        >
          <defs>
            <radialGradient id="globeGlow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor={hasCrisis ? "#f59e0b" : "#22d3ee"} stopOpacity="0.22" />
              <stop offset="55%" stopColor="#1d4ed8" stopOpacity="0.10" />
              <stop offset="100%" stopColor="#05070c" stopOpacity="0" />
            </radialGradient>
          </defs>

          {/* Ambient Sphere Halo */}
          <circle cx="320" cy="158" r="145" fill="url(#globeGlow)" />

          {/* Radiating Neural Data Rays (Cyan & Amber) */}
          {Array.from({ length: 28 }).map((_, i) => {
            const angle = (i * Math.PI * 2) / 28;
            const r1 = 104;
            const r2 = i % 3 === 0 ? 152 : 132;
            const x1 = 320 + Math.cos(angle) * r1;
            const y1 = 158 + Math.sin(angle) * r1;
            const x2 = 320 + Math.cos(angle) * r2;
            const y2 = 158 + Math.sin(angle) * r2;
            const isAmber = hasCrisis ? i % 2 === 0 : i % 4 === 0;
            return (
              <line
                key={i}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke={isAmber ? "#f59e0b" : "#22d3ee"}
                strokeWidth={i % 3 === 0 ? 1.4 : 0.8}
                strokeOpacity={isAmber ? 0.55 : 0.35}
              />
            );
          })}

          {/* Sphere Latitude & Longitude Rings */}
          <circle
            cx="320"
            cy="158"
            r="104"
            fill="rgba(9,14,23,0.72)"
            stroke="rgba(34,211,238,0.35)"
            strokeWidth="1.2"
          />
          <ellipse
            cx="320"
            cy="158"
            rx="104"
            ry="38"
            fill="none"
            stroke="rgba(59,130,246,0.28)"
            strokeWidth="0.9"
          />
          <ellipse
            cx="320"
            cy="158"
            rx="104"
            ry="72"
            fill="none"
            stroke="rgba(34,211,238,0.2)"
            strokeWidth="0.8"
          />
          <ellipse
            cx="320"
            cy="158"
            rx="44"
            ry="104"
            fill="none"
            stroke="rgba(245,158,11,0.25)"
            strokeWidth="0.9"
          />
          <ellipse
            cx="320"
            cy="158"
            rx="78"
            ry="104"
            fill="none"
            stroke="rgba(34,211,238,0.22)"
            strokeWidth="0.8"
          />

          {/* Inter-node Neural Pathways */}
          {GLOBE_NODES.map((n, idx) => {
            const next = GLOBE_NODES[(idx + 1) % GLOBE_NODES.length];
            const hot = affectedSet.has(n.id) || affectedSet.has(next.id);
            return (
              <line
                key={`link-${n.id}`}
                x1={n.cx}
                y1={n.cy}
                x2={next.cx}
                y2={next.cy}
                stroke={hot ? "#f59e0b" : "#22d3ee"}
                strokeWidth={hot ? 1.6 : 0.9}
                strokeOpacity={hot ? 0.85 : 0.35}
                className={hot ? "edge-flow" : undefined}
              />
            );
          })}

          {/* Central GOSQR Intelligence Core */}
          <circle
            cx="320"
            cy="158"
            r="22"
            fill="rgba(12,20,32,0.92)"
            stroke={hasCrisis ? "#f59e0b" : "#22d3ee"}
            strokeWidth="1.5"
            className="globe-pulse"
          />
          <text
            x="320"
            y="156"
            textAnchor="middle"
            fill="#f8fafc"
            fontSize="8.5"
            fontWeight="700"
            letterSpacing="1"
          >
            GOSQR
          </text>
          <text x="320" y="166" textAnchor="middle" fill="#38bdf8" fontSize="6.5">
            AI CORE
          </text>

          {/* Interactive Entity Callouts */}
          {GLOBE_NODES.map((n) => {
            const isAffected = affectedSet.has(n.id);
            const isSelected = selectedNodeId === n.id;
            const color = isAffected ? "#f59e0b" : isSelected ? "#22d3ee" : "#38bdf8";
            return (
              <g
                key={n.id}
                onClick={() => onSelectNode(n.id)}
                className="cursor-pointer"
              >
                <line
                  x1="320"
                  y1="158"
                  x2={n.cx}
                  y2={n.cy}
                  stroke={color}
                  strokeWidth="0.7"
                  strokeOpacity="0.28"
                />
                <circle
                  cx={n.cx}
                  cy={n.cy}
                  r={isAffected || isSelected ? 5 : 3.5}
                  fill={isAffected ? "#f59e0b" : "#22d3ee"}
                />
                <rect
                  x={n.cx + 8}
                  y={n.cy - 10}
                  width="92"
                  height="19"
                  rx="3"
                  fill="rgba(9,14,23,0.9)"
                  stroke={isAffected ? "rgba(245,158,11,0.6)" : "rgba(110,140,180,0.3)"}
                  strokeWidth="0.8"
                />
                <text x={n.cx + 13} y={n.cy + 2} fill="#e2e8f0" fontSize="8" fontWeight="600">
                  {n.label}
                </text>
              </g>
            );
          })}
        </svg>

        {/* Central Intelligence Question & Situation Overlay */}
        <div className="w-full border-t border-slate-800/80 pt-3 pb-2 px-2">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="max-w-xl space-y-1">
              <div className="text-[10px] font-mono uppercase tracking-widest text-amber-400">
                ACTIVE CONTEXT • {openIncidents} SIGNAL(S) MONITORED
              </div>
              <h2 className="text-xl md:text-2xl font-semibold text-white tracking-tight">
                What&apos;s changing across {companyName}?
              </h2>
              <p className="text-xs text-slate-300 leading-relaxed">{situationSummary}</p>
            </div>

            <div className="grid grid-cols-3 gap-2 text-[11px] shrink-0">
              <div className="rounded border border-slate-800 bg-[#090E17] px-3 py-2">
                <div className="text-[9px] uppercase text-slate-500">SLA Exposure</div>
                <div className="font-semibold text-white tabular-nums mt-0.5">
                  ${slaExposureUsd.toLocaleString()}
                </div>
              </div>
              <div className="rounded border border-slate-800 bg-[#090E17] px-3 py-2">
                <div className="text-[9px] uppercase text-slate-500">Impacted Depts</div>
                <div className="font-semibold text-amber-300 tabular-nums mt-0.5">
                  {affectedDepartments.length || 0} / 5
                </div>
              </div>
              <div className="rounded border border-slate-800 bg-[#090E17] px-3 py-2">
                <div className="text-[9px] uppercase text-slate-500">Updated</div>
                <div className="font-semibold text-cyan-300 tabular-nums mt-0.5">
                  {lastUpdated}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Quick Problem / Briefing Dispatch Bar */}
      <form
        onSubmit={handleDispatch}
        className="flex items-center gap-2 border-t border-slate-800 bg-[#090E17] px-3 py-2"
      >
        <Sparkles className="h-4 w-4 text-amber-400 shrink-0" />
        <input
          value={quickPrompt}
          onChange={(e) => setQuickPrompt(e.target.value)}
          placeholder="Describe a new enterprise problem or ask GOSQR to investigate..."
          className="flex-1 bg-transparent text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none"
        />
        <button
          type="button"
          onClick={onOpenInvestigation}
          className="hidden sm:inline-flex items-center gap-1 rounded border border-slate-700 bg-[#0C1420] px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-500/40"
        >
          Open Investigation <ArrowRight className="h-3 w-3" />
        </button>
        <button
          type="submit"
          className="inline-flex items-center gap-1 rounded bg-amber-500 px-3 py-1 text-[11px] font-semibold text-slate-950 hover:bg-amber-400 transition"
        >
          Dispatch <Send className="h-3 w-3" />
        </button>
      </form>
    </div>
  );
}
