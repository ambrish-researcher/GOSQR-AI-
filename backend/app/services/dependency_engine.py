"""Enterprise Dependency & Context Engine built on NetworkX over stored tenant edges."""

from __future__ import annotations

from typing import Any
import networkx as nx

from app.services.store import TenantStore


def build_dependency_graph(store: TenantStore, company_id: str) -> nx.DiGraph:
    """Build a directed graph strictly from stored tenant `dependencies` edges."""
    graph = nx.DiGraph()
    edges = store.list_collection(company_id, "dependencies")
    for e in edges:
        graph.add_node(
            e["source_id"],
            label=e["source_label"],
            entity_type=e["source_type"],
            department=e["source_department"],
        )
        graph.add_node(
            e["target_id"],
            label=e["target_label"],
            entity_type=e["target_type"],
            department=e["target_department"],
        )
        graph.add_edge(
            e["source_id"],
            e["target_id"],
            edge_id=e["edge_id"],
            relation=e["relation"],
            criticality=e.get("criticality", "high"),
        )
    return graph


def get_graph_payload(store: TenantStore, company_id: str) -> dict[str, Any]:
    graph = build_dependency_graph(store, company_id)
    nodes = [{"id": nid, **attrs} for nid, attrs in graph.nodes(data=True)]
    edges = [
        {"source": u, "target": v, **attrs} for u, v, attrs in graph.edges(data=True)
    ]
    return {"nodes": nodes, "edges": edges, "node_count": len(nodes), "edge_count": len(edges)}


def traverse_downstream(
    store: TenantStore,
    company_id: str,
    root_entity_id: str,
) -> dict[str, Any]:
    """Traverse all downstream entities, affected departments, and causal explanation paths."""
    graph = build_dependency_graph(store, company_id)
    if root_entity_id not in graph:
        return {
            "root_entity_id": root_entity_id,
            "found": False,
            "downstream_entities": [],
            "affected_departments": [],
            "paths": [],
        }

    descendants = list(nx.descendants(graph, root_entity_id))
    affected_depts: set[str] = {graph.nodes[root_entity_id].get("department", "operations")}
    paths: list[dict[str, Any]] = []
    downstream_entities: list[dict[str, Any]] = []

    for target_id in descendants:
        node_attrs = graph.nodes[target_id]
        dept = node_attrs.get("department", "operations")
        affected_depts.add(dept)
        downstream_entities.append({"id": target_id, **node_attrs})
        for path in nx.all_simple_paths(graph, root_entity_id, target_id):
            steps = []
            for i in range(len(path) - 1):
                u, v = path[i], path[i + 1]
                edge_data = graph.edges[u, v]
                steps.append(
                    f"{graph.nodes[u].get('label', u)} --[{edge_data.get('relation', 'depends_on')}]--> {graph.nodes[v].get('label', v)}"
                )
            paths.append(
                {
                    "target_id": target_id,
                    "target_department": dept,
                    "hop_count": len(path) - 1,
                    "explanation": " -> ".join(steps),
                }
            )

    return {
        "root_entity_id": root_entity_id,
        "root_label": graph.nodes[root_entity_id].get("label", root_entity_id),
        "found": True,
        "downstream_entities": downstream_entities,
        "affected_departments": sorted(affected_depts),
        "paths": paths,
    }
