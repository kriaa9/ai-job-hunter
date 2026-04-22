from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha1
from typing import Any

from pydantic import BaseModel, Field


def make_job_id(seed: str) -> str:
    token = seed.strip().lower() or "missing-seed"
    digest = sha1(token.encode("utf-8")).hexdigest()[:10]
    return f"job_{digest}"


class Job(BaseModel):
    id: str
    title: str
    company: str = "Unknown"
    location: str = "Unknown"
    url: str
    description: str = ""
    seniority: str = ""
    contract_type: str = ""
    source: str = ""
    remote: bool = False
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "Job":
        title = str(payload.get("title") or "Untitled role").strip()
        company = str(payload.get("company") or "Unknown").strip()
        location = str(payload.get("location") or "Unknown").strip()
        description = str(payload.get("description") or "").strip()
        seniority = str(payload.get("seniority") or "").strip()
        contract_type = str(payload.get("contract_type") or "").strip()
        source = str(payload.get("source") or "").strip()
        remote = bool(payload.get("remote", False))

        url = str(payload.get("url") or "").strip()
        if not url:
            fallback_seed = f"{title}:{company}:{location}"
            url = f"https://placeholder.local/{make_job_id(fallback_seed)}"

        job_id = str(payload.get("id") or make_job_id(url))

        return cls(
            id=job_id,
            title=title,
            company=company,
            location=location,
            url=url,
            description=description,
            seniority=seniority,
            contract_type=contract_type,
            source=source,
            remote=remote,
            raw=dict(payload),
        )


class ScoreResult(BaseModel):
    score: int = Field(ge=0, le=100)
    reasons: list[str] = Field(default_factory=list)
    breakdown: dict[str, int] = Field(default_factory=dict)


class ApplicationEntry(BaseModel):
    id: str
    title: str
    company: str
    location: str
    url: str
    score: int = Field(ge=0, le=100)
    cv_path: str
    cl_path: str
    status: str
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    notes: str = ""
