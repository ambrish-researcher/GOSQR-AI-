"""Data ingestion, validation, schema detection, and duplicate detection for CSV, XLSX, and JSON."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from typing import Any
from uuid import uuid4
from xml.etree import ElementTree

from app.models.domain import IngestionJob, ProvenanceMeta, utc_now_iso
from app.services.store import TENANT_COLLECTIONS, TenantStore

REQUIRED_FIELDS_BY_COLLECTION: dict[str, tuple[str, ...]] = {
    "finance_records": ("category", "monthly_budget_usd", "actual_spend_usd"),
    "datacenters": ("name", "region", "total_power_mw"),
    "gpu_inventory": ("datacenter_id", "model_name", "total_units"),
    "workloads": ("name", "department", "required_gpus"),
    "purchase_orders": ("supplier_id", "item_description", "quantity"),
    "customers": ("name", "tier", "annual_contract_value_usd"),
    "security_policies": ("principal_name", "principal_type", "allowed_scopes"),
}

ID_FIELD_BY_COLLECTION: dict[str, str] = {
    "finance_records": "record_id",
    "datacenters": "datacenter_id",
    "gpu_inventory": "gpu_id",
    "workloads": "workload_id",
    "purchase_orders": "po_id",
    "customers": "customer_id",
    "security_policies": "policy_id",
}


def parse_xlsx_bytes(raw_bytes: bytes) -> list[dict[str, Any]]:
    """Parse the first worksheet of an .xlsx file using Python stdlib only."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ElementTree.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.iter():
                if si.tag.endswith("}si"):
                    texts = [t.text or "" for t in si.iter() if t.tag.endswith("}t")]
                    shared_strings.append("".join(texts))

        sheet_name = next(
            (n for n in sorted(zf.namelist()) if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")),
            None,
        )
        if not sheet_name:
            raise ValueError("No worksheet found inside XLSX archive.")

        sheet_root = ElementTree.fromstring(zf.read(sheet_name))
        rows: list[list[str]] = []
        for row_el in sheet_root.iter():
            if not row_el.tag.endswith("}row"):
                continue
            cells: list[str] = []
            for c in row_el:
                if not c.tag.endswith("}c"):
                    continue
                cell_type = c.attrib.get("t", "")
                val_el = next((ch for ch in c if ch.tag.endswith("}v")), None)
                val = val_el.text if val_el is not None and val_el.text is not None else ""
                if cell_type == "s" and val.isdigit():
                    idx = int(val)
                    val = shared_strings[idx] if idx < len(shared_strings) else val
                elif cell_type == "inlineStr":
                    val = "".join(t.text or "" for t in c.iter() if t.tag.endswith("}t"))
                cells.append(val)
            if any(cell != "" for cell in cells):
                rows.append(cells)

        if len(rows) < 2:
            return []
        headers = [h.strip() for h in rows[0]]
        records: list[dict[str, Any]] = []
        for r in rows[1:]:
            row_dict = {headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers)) if headers[i]}
            records.append(row_dict)
        return records


def parse_uploaded_payload(file_name: str, raw_bytes: bytes) -> tuple[str, list[dict[str, Any]]]:
    lower = file_name.lower()
    if lower.endswith(".csv"):
        text = raw_bytes.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return "csv", [dict(row) for row in reader]
    if lower.endswith(".json"):
        parsed = json.loads(raw_bytes.decode("utf-8"))
        if isinstance(parsed, dict):
            if "records" in parsed and isinstance(parsed["records"], list):
                return "json", parsed["records"]
            return "json", [parsed]
        if isinstance(parsed, list):
            return "json", [item for item in parsed if isinstance(item, dict)]
        raise ValueError("JSON upload must be an object or array of objects.")
    if lower.endswith(".xlsx"):
        return "xlsx", parse_xlsx_bytes(raw_bytes)
    raise ValueError("Unsupported file format. Allowed formats: .csv, .xlsx, .json")


def _coerce_value(val: Any) -> Any:
    if isinstance(val, str):
        stripped = val.strip()
        if stripped == "":
            return stripped
        try:
            if "." in stripped:
                return float(stripped)
            return int(stripped)
        except ValueError:
            return stripped
    return val


def preview_ingestion(
    store: TenantStore,
    company_id: str,
    file_name: str,
    raw_bytes: bytes,
    target_collection: str,
    field_mapping: dict[str, str] | None = None,
) -> dict[str, Any]:
    if target_collection not in TENANT_COLLECTIONS:
        raise ValueError(f"Invalid target collection: {target_collection}")

    file_format, rows = parse_uploaded_payload(file_name, raw_bytes)
    detected_columns = list(rows[0].keys()) if rows else []
    mapping = field_mapping or {col: col for col in detected_columns}

    required = REQUIRED_FIELDS_BY_COLLECTION.get(target_collection, ())
    id_field = ID_FIELD_BY_COLLECTION.get(target_collection, "id")
    existing_docs = store.list_collection(company_id, target_collection)
    existing_ids = {d.get(id_field) for d in existing_docs if d.get(id_field)}

    valid_records: list[dict[str, Any]] = []
    errors: list[str] = []
    duplicate_count = 0
    seen_ids: set[str] = set()

    for idx, row in enumerate(rows, start=1):
        mapped = {mapping.get(k, k): _coerce_value(v) for k, v in row.items()}
        missing = [f for f in required if mapped.get(f) in (None, "")]
        if missing:
            errors.append(f"Row {idx}: missing required fields {', '.join(missing)}")
            continue
        rec_id = str(mapped.get(id_field) or f"{target_collection[:3]}-{uuid4().hex[:8]}")
        mapped[id_field] = rec_id
        if rec_id in existing_ids or rec_id in seen_ids:
            duplicate_count += 1
            continue
        seen_ids.add(rec_id)
        valid_records.append(mapped)

    return {
        "file_name": file_name,
        "file_format": file_format,
        "target_collection": target_collection,
        "detected_columns": detected_columns,
        "suggested_mapping": mapping,
        "total_rows": len(rows),
        "valid_rows": len(valid_records),
        "duplicate_rows": duplicate_count,
        "error_rows": len(errors),
        "errors": errors[:25],
        "preview_rows": valid_records[:10],
        "valid_records": valid_records,
    }


def commit_ingestion(
    store: TenantStore,
    company_id: str,
    actor_uid: str,
    file_name: str,
    file_format: str,
    target_collection: str,
    records: list[dict[str, Any]],
    total_rows: int,
    duplicate_rows: int,
    errors: list[str],
) -> dict[str, Any]:
    id_field = ID_FIELD_BY_COLLECTION.get(target_collection, "id")
    provenance = ProvenanceMeta(
        source_system=f"upload:{file_format}",
        source_ref=file_name,
        observed_at=utc_now_iso(),
        ingested_at=utc_now_iso(),
        synthetic=False,
        reliability_score=0.9,
    ).model_dump()

    committed = 0
    for rec in records:
        rec_id = str(rec.get(id_field) or f"{target_collection[:3]}-{uuid4().hex[:8]}")
        payload = {**rec, id_field: rec_id, "company_id": company_id, "provenance": provenance}
        store.put_doc(company_id, target_collection, rec_id, payload)
        committed += 1

    job_id = f"job-{uuid4().hex[:10]}"
    job = IngestionJob(
        job_id=job_id,
        company_id=company_id,
        file_name=file_name,
        file_format=file_format if file_format in ("csv", "xlsx", "json", "api", "live_event") else "json",
        target_collection=target_collection,
        total_rows=total_rows,
        valid_rows=committed,
        duplicate_rows=duplicate_rows,
        error_rows=len(errors),
        errors=errors,
        status="completed",
    ).model_dump()
    store.put_doc(company_id, "ingestion_jobs", job_id, job)

    store.append_audit_log(
        company_id=company_id,
        actor_uid=actor_uid,
        actor_role="company_admin",
        action="INGESTION_COMMITTED",
        resource_type=target_collection,
        resource_id=job_id,
        details={"committed": committed, "duplicates": duplicate_rows, "errors": len(errors)},
    )

    # Intelligence Extraction: detect operational anomalies in newly imported records
    detected_anomalies: list[str] = []
    for rec in records:
        rec_id = str(rec.get(id_field, ""))
        if target_collection == "finance_records":
            budget = float(rec.get("monthly_budget_usd", 0) or 0)
            spend = float(rec.get("actual_spend_usd", 0) or 0)
            if budget > 0 and spend > budget:
                detected_anomalies.append(
                    f"Budget overrun in {rec.get('category', rec_id)}: spend ${spend:,.0f} > budget ${budget:,.0f}"
                )
        elif target_collection == "purchase_orders" and int(rec.get("delay_days", 0) or 0) > 0:
            detected_anomalies.append(
                f"PO {rec_id} imported with {rec.get('delay_days')} day(s) supplier delay"
            )
        elif target_collection == "security_policies" and rec.get("misconfigured") is True:
            detected_anomalies.append(f"Misconfigured security policy imported: {rec_id}")

    if detected_anomalies:
        inc_id = f"inc-imp-{uuid4().hex[:8]}"
        inc = {
            "incident_id": inc_id,
            "company_id": company_id,
            "title": f"[IMPORTED DATA FINDING] {len(detected_anomalies)} Anomaly(ies) in {file_name}",
            "category": "operational",
            "severity": "medium",
            "affected_entity_ids": [str(records[0].get(id_field, "dc-austin-1"))],
            "affected_departments": ["finance" if target_collection == "finance_records" else "procurement"],
            "independent_condition": False,
            "description": " | ".join(detected_anomalies),
            "status": "open",
            "origin": "imported_data",
            "detected_at": utc_now_iso(),
            "provenance": provenance,
        }
        store.put_doc(company_id, "incidents", inc_id, inc)

    job["detected_anomalies"] = detected_anomalies
    return job
