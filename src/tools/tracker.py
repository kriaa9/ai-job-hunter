from __future__ import annotations

import json
from typing import Any

from src.config import get_settings
from src.models import ApplicationEntry, Job


def _read_store() -> list[dict[str, Any]]:
    settings = get_settings()
    path = settings.data_file

    if not path.exists():
        return []

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []

    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        return [payload]
    return []


def _write_store(rows: list[dict[str, Any]]) -> None:
    settings = get_settings()
    settings.data_file.parent.mkdir(parents=True, exist_ok=True)
    settings.data_file.write_text(
        json.dumps(rows, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def save_application(job: dict[str, Any], cv_path: str, cl_path: str, status: str) -> dict[str, Any]:
    job_model = Job.from_payload(job)

    entry = ApplicationEntry(
        id=job_model.id,
        title=job_model.title,
        company=job_model.company,
        location=job_model.location,
        url=job_model.url,
        score=int(job.get("score", 0)),
        cv_path=cv_path,
        cl_path=cl_path,
        status=status,
        notes=str(job.get("notes", "")),
    )

    rows = _read_store()
    entry_payload = entry.model_dump()

    replaced = False
    for index, row in enumerate(rows):
        if str(row.get("id")) == entry.id:
            rows[index] = entry_payload
            replaced = True
            break

    if not replaced:
        rows.append(entry_payload)

    _write_store(rows)
    return entry_payload


def list_applications(status: str | None = None) -> list[dict[str, Any]]:
    rows = _read_store()
    if status is not None:
        wanted = status.strip().lower()
        rows = [row for row in rows if str(row.get("status", "")).lower() == wanted]

    rows.sort(key=lambda row: str(row.get("created_at", "")), reverse=True)
    return rows
