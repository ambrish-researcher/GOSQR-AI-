"use client";

import React, { useState } from "react";
import { ZoomIn, ZoomOut, RotateCcw } from "lucide-react";

export interface GraphNode {
  id: string;
  label: string;
  department: string;
  entity_type: string;
}

export interface GraphEdge {
  source: string;
  target: string;
  relation: string;
  criticality?: string;
}

const NODE_COORDS: Record<string, { x: number; y: number }> = {
  "sup-apex-silicon": { x: 110, y: 110 },
  "po-gpu-2026-884": { x: 265, y: 110 },
  "dc-austin-1": { x: 110, y: 240 },
  "dc-frankfurt-2": { x: 110, y: 360 },
  "gpu-pool-dc1-h100": { x: 300, y: 240 },
  "gpu-pool-dc2-h100": { x: 300, y: 360 },
  "wl-meridian-fraud-inf": { x: 540, y: 135 },
  "wl-helix-diagnostics-inf": { x: 540, y: 240 },
  "wl-rnd-foundation-v4": { x: 540, y: 345 },
  "sla-meridian-01": { x: 745, y: 135 },
  "cust-meridian-bank": { x: 745, y: 345 },
  "fin-infra-ops": { x: 855, y: 240 },
};

const DEPT_COLORS: Record<string, string> = {
  procurement: "#22d3ee",
  infrastructure: "#3b82f6",
  research_development: "#a78bfa",
  customer_operations: "#10b981",
  finance: "#f59e0b",
  security_compliance: "#ef4444",
};

export function EnterpriseGraph({
  nodes,
  edges,
  selectedNodeId,
  affectedEntityIds = [],
  highlightedTargets = [],
  simStatus = "idle",
  departmentFilter = "all",
  onSelectNode,
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
  selectedNodeId: string;
  affectedEntityIds?: string[];
  highlightedTargets?: string[];
  simStatus?: string;
  departmentFilter?: string;
  onSelectNode: (nodeId: string) => void;
}) {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });

  const filteredNodes =
    departmentFilter === "all"
      ? nodes
      : nodes.filter((n) => n.department === departmentFilter);
  const visibleIds = new Set(filteredNodes.map((n) => n.id));
  const filteredEdges = edges.filter(
    (e) => visibleIds.has(e.source) && visibleIds.has(e.target)
  );

  const affectedSet = new Set(affectedEntityIds);
  const downstreamSet = new Set(highlightedTargets);

  const positioned = filteredNodes.map((n, idx) => {
    const preset = NODE_COORDS[n.id];
    if (preset) return { ...n, ...preset };
    const col = idx % 4;
    const row = Math.floor(idx / 4);
    return { ...n, x: 140 + col * 210, y: 90 + row * 115 };
  });

  const posMap = new Map(positioned.map((n) => [n.id, n]));
  const isCrisis = simStatus === "running" || affectedSet.size > 0;

  return (
    <div className="relative w-full overflow-hidden rounded-md border border-slate-800 bg-[#060A12]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-3 py-2 text-[11px] text-slate-400">
        <div className="flex items-center gap-3">
          <span className="font-semibold text-cyan-300">ENTERPRISE DEPENDENCY GRAPH</span>
          <span className="tabular-nums">• {filteredNodes.length} Nodes • {filteredEdges.length} Edges</span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(1.6, Number((z + 0.15).toFixed(2))))}
            title="Zoom In"
            className="rounded border border-slate-700 bg-[#0C1420] p-1 text-slate-300 hover:border-cyan-500/40"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(0.65, Number((z - 0.15).toFixed(2))))}
            title="Zoom Out"
            className="rounded border border-slate-700 bg-[#0C1420] p-1 text-slate-300 hover:border-cyan-500/40"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => {
              setZoom(1);
              setPan({ x: 0, y: 0 });
            }}
            title="Reset View"
            className="rounded border border-slate-700 bg-[#0C1420] p-1 text-slate-300 hover:border-cyan-500/40"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <svg
        viewBox="0 0 960 430"
        className="w-full h-[360px] md:h-[420px] select-none cursor-grab active:cursor-grabbing"
        onMouseDown={(e) => {
          setDragging(true);
          setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
        }}
        onMouseMove={(e) => {
          if (!dragging) return;
          setPan({ x: e.clientX - dragStart.x, y: e.clientY - dragStart.y });
        }}
        onMouseUp={() => setDragging(false)}
        onMouseLeave={() => setDragging(false)}
        role="img"
        aria-label="Interactive Enterprise Dependency Graph"
      >
        <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
          {filteredEdges.map((e, idx) => {
            const s = posMap.get(e.source);
            const t = posMap.get(e.target);
            if (!s || !t) return null;
            const hot =
              affectedSet.has(e.source) ||
              affectedSet.has(e.target) ||
              e.source === selectedNodeId ||
              downstreamSet.has(e.target);
            const stroke = hot && isCrisis ? "#ef4444" : hot ? "#f59e0b" : "#22d3ee";
            const midX = (s.x + t.x) / 2;
            const midY = (s.y + t.y) / 2 - 7;
            return (
              <g key={`${e.source}-${e.target}-${idx}`}>
                <line
                  x1={s.x}
                  y1={s.y}
                  x2={t.x}
                  y2={t.y}
                  stroke={stroke}
                  strokeWidth={hot ? 2 : 1.1}
                  strokeOpacity={hot ? 0.9 : 0.35}
                  className={hot ? "edge-flow" : undefined}
                />
                <text x={midX} y={midY} textAnchor="middle" fill={hot ? "#e2e8f0" : "#64748b"} fontSize="8">
                  {e.relation}
                </text>
              </g>
            );
          })}

          {positioned.map((n) => {
            const isSelected = n.id === selectedNodeId;
            const isAffected = affectedSet.has(n.id);
            const isDownstream = downstreamSet.has(n.id);
            const deptColor = DEPT_COLORS[n.department] || "#22d3ee";
            const border = isAffected
              ? "#ef4444"
              : isSelected
              ? "#22d3ee"
              : isDownstream
              ? "#f59e0b"
              : deptColor;

            return (
              <g
                key={n.id}
                transform={`translate(${n.x}, ${n.y})`}
                onClick={(ev) => {
                  ev.stopPropagation();
                  onSelectNode(n.id);
                }}
                className="cursor-pointer"
              >
                <rect
                  x="-76"
                  y="-24"
                  width="152"
                  height="48"
                  rx="5"
                  fill={isAffected ? "rgba(45, 14, 22, 0.95)" : "#0C1420"}
                  stroke={border}
                  strokeWidth={isSelected || isAffected ? 2 : 1}
                />
                <circle cx="-62" cy="-8" r="3" fill={border} />
                <text x="-53" y="-5" fill="#94a3b8" fontSize="7.5" fontWeight="600">
                  {n.department.toUpperCase()}
                </text>
                <text x="0" y="12" textAnchor="middle" fill="#f8fafc" fontSize="10" fontWeight="600">
                  {n.label.length > 22 ? `${n.label.slice(0, 21)}…` : n.label}
                </text>
              </g>
            );
          })}
        </g>
      </svg>
    </div>
  );
}
