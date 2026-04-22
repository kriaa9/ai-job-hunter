from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from src.config import get_settings
from src.models import Job, make_job_id

LOGGER = logging.getLogger(__name__)
REQUEST_TIMEOUT = 20.0
FRANCE_TOKENS = (
    "france",
    "paris",
    "lyon",
    "lille",
    "marseille",
    "toulouse",
    "bordeaux",
    "nantes",
    "rennes",
    "fr",
)
REMOTE_ONLY_TOKENS = (
    "remote",
    "anywhere",
    "worldwide",
    "global",
    "distributed",
    "europe",
    "emea",
    "eu",
)
THEMATIC_TERMS = (
    "python",
    "django",
    "flask",
    "fastapi",
    "javascript",
    "react",
    "node",
    "web",
    "frontend",
    "backend",
    "full stack",
    "fullstack",
    "developer",
    "engineer",
    "software",
    "intern",
    "internship",
    "stage",
    "alternance",
)
GEO_RESTRICTED_TOKENS = (
    "us",
    "usa",
    "united states",
    "uk",
    "united kingdom",
    "germany",
    "poland",
    "canada",
    "india",
    "australia",
    "japan",
    "singapore",
)
REMOTE_SCOPE_TOKENS = (
    "france",
    "french",
    "tunisia",
    "tunis",
    "europe",
    "emea",
    "eu",
    "global",
    "worldwide",
    "anywhere",
    "international",
)


def _safe_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value).strip() or default


def _location_matches(job_location: str, target_location: str, remote: bool = False) -> bool:
    jl = (job_location or "").lower()
    tl = (target_location or "").lower().strip()

    if not tl:
        return True

    if "france" in tl:
        if remote:
            return True
        return any(token in jl for token in FRANCE_TOKENS)

    return tl in jl or remote


def _is_restricted_for_france(location_text: str) -> bool:
    text = location_text.lower()
    if any(token in text for token in ("france", "french", "fr")):
        return False
    return any(token in text for token in GEO_RESTRICTED_TOKENS)


def _is_geo_restricted(text: str) -> bool:
    lowered = text.lower()
    if any(token in lowered for token in ("france", "french", "tunisia", "tunis")):
        return False
    return any(token in lowered for token in GEO_RESTRICTED_TOKENS)


def _is_remote_scope_eligible(text: str) -> bool:
    lowered = text.lower()
    return any(token in lowered for token in REMOTE_SCOPE_TOKENS)


def _normalize_job(
    *,
    title: str,
    company: str,
    location: str,
    url: str,
    description: str,
    contract_type: str,
    seniority: str,
    source: str,
    remote: bool,
    raw: dict[str, Any],
) -> dict[str, Any]:
    payload = {
        "id": make_job_id(url or f"{title}:{company}:{location}"),
        "title": title,
        "company": company,
        "location": location,
        "url": url,
        "description": description,
        "contract_type": contract_type,
        "seniority": seniority,
        "source": source,
        "remote": remote,
        "raw": raw,
    }
    return Job.from_payload(payload).model_dump()


def _fetch_adzuna_jobs(query: str, location: str, limit: int) -> list[dict[str, Any]]:
    settings = get_settings()
    if not settings.adzuna_app_id or not settings.adzuna_app_key:
        return []

    endpoint = "https://api.adzuna.com/v1/api/jobs/fr/search/1"
    params = {
        "app_id": settings.adzuna_app_id,
        "app_key": settings.adzuna_app_key,
        "results_per_page": limit,
        "what": query,
        "where": location,
        "content-type": "application/json",
    }

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT, headers={"User-Agent": "ai-job-hunter/0.1"}) as client:
            response = client.get(endpoint, params=params)
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        LOGGER.warning("Adzuna request failed: %s", exc)
        return []

    jobs: list[dict[str, Any]] = []
    for item in payload.get("results", []):
        if not isinstance(item, dict):
            continue

        loc_payload = item.get("location") if isinstance(item.get("location"), dict) else {}
        item_location = _safe_text(loc_payload.get("display_name"), "France")
        remote = "remote" in item_location.lower()

        if not _location_matches(item_location, location, remote=remote):
            continue

        job = _normalize_job(
            title=_safe_text(item.get("title"), "Untitled role"),
            company=_safe_text(item.get("company", {}).get("display_name") if isinstance(item.get("company"), dict) else item.get("company"), "Unknown"),
            location=item_location,
            url=_safe_text(item.get("redirect_url"), ""),
            description=_safe_text(item.get("description"), ""),
            contract_type=_safe_text(item.get("contract_time"), ""),
            seniority="",
            source="adzuna",
            remote=remote,
            raw=item,
        )
        jobs.append(job)

    return jobs[:limit]


def _fetch_remoteok_jobs(query: str, location: str, limit: int) -> list[dict[str, Any]]:
    endpoint = "https://remoteok.com/api"
    query_terms = [term.lower() for term in query.split() if len(term) >= 3]

    try:
        with httpx.Client(
            timeout=REQUEST_TIMEOUT,
            headers={
                "User-Agent": "ai-job-hunter/0.1",
                "Accept": "application/json",
            },
        ) as client:
            response = client.get(endpoint)
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        LOGGER.warning("RemoteOK request failed: %s", exc)
        return []

    if not isinstance(payload, list):
        return []

    jobs_primary: list[dict[str, Any]] = []
    jobs_secondary: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue

        title = _safe_text(item.get("position") or item.get("title"), "")
        if not title:
            continue

        tags = item.get("tags") if isinstance(item.get("tags"), list) else []
        tags_text = " ".join(str(tag) for tag in tags)
        description = _safe_text(item.get("description"), "")
        haystack = f"{title} {description} {tags_text}".lower()
        direct_match = True if not query_terms else any(term in haystack for term in query_terms)
        thematic_match = any(term in haystack for term in THEMATIC_TERMS)
        if not direct_match and not thematic_match:
            continue

        item_location = _safe_text(item.get("location"), "Remote")
        item_location_lc = item_location.lower()
        eligibility_text = f"{title} {description} {tags_text} {item_location}".lower()
        remote_candidate = bool(item.get("remote", False)) or any(
            token in item_location_lc for token in REMOTE_ONLY_TOKENS
        )
        remote_flag = (
            remote_candidate
            and _is_remote_scope_eligible(eligibility_text)
            and not _is_geo_restricted(eligibility_text)
        )

        if not _location_matches(item_location, location, remote=remote_flag):
            continue

        raw_url = _safe_text(item.get("url"), "")
        if raw_url.startswith("/"):
            raw_url = f"https://remoteok.com{raw_url}"
        if not raw_url:
            slug = _safe_text(item.get("slug") or item.get("id"), make_job_id(title))
            raw_url = f"https://remoteok.com/remote-jobs/{slug}"

        contract_match = re.search(
            r"\b(internship|intern|stage|alternance|apprentice|apprenticeship)\b",
            haystack,
        )
        contract_type = "internship" if contract_match else ""

        job = _normalize_job(
            title=title,
            company=_safe_text(item.get("company"), "Unknown"),
            location=item_location,
            url=raw_url,
            description=description,
            contract_type=contract_type,
            seniority="",
            source="remoteok",
            remote=remote_flag,
            raw=item,
        )
        if direct_match:
            jobs_primary.append(job)
        else:
            jobs_secondary.append(job)

    return (jobs_primary + jobs_secondary)[:limit]


def _fetch_france_travail_jobs(query: str, location: str, limit: int) -> list[dict[str, Any]]:
    settings = get_settings()
    if not settings.france_travail_client_id or not settings.france_travail_client_secret:
        return []

    # Placeholder for the OAuth flow + search endpoint integration.
    # Kept optional in v1 to avoid hard-failing local setup.
    LOGGER.info(
        "France Travail credentials found, but this v1 uses Adzuna + RemoteOK by default."
    )
    _ = query, location, limit
    return []


def _merge_dedupe(*groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for jobs in groups:
        for job in jobs:
            job_id = _safe_text(job.get("id"), make_job_id(_safe_text(job.get("url"), "")))
            if job_id in seen_ids:
                continue
            seen_ids.add(job_id)

            row = dict(job)
            row["id"] = job_id
            merged.append(row)

    return merged


def search_jobs(query: str, location: str = "France", limit: int = 10) -> list[dict[str, Any]]:
    query = query.strip()
    location = location.strip() or "France"
    limit = max(1, min(limit, 50))

    if not query:
        return []

    provider_limit = max(limit, 10)
    adzuna_jobs = _fetch_adzuna_jobs(query=query, location=location, limit=provider_limit)
    remoteok_jobs = _fetch_remoteok_jobs(query=query, location=location, limit=provider_limit)
    france_travail_jobs = _fetch_france_travail_jobs(query=query, location=location, limit=provider_limit)

    merged = _merge_dedupe(adzuna_jobs, remoteok_jobs, france_travail_jobs)
    return merged[:limit]
