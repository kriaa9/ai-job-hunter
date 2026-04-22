from __future__ import annotations

import re
from typing import Any

from src.models import ScoreResult

LOCATION_MAX = 25
STACK_MAX = 35
SENIORITY_MAX = 20
CONTRACT_MAX = 10
QUALITY_MAX = 10


def _contains_any(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)


def _extract_max_years(text: str) -> int | None:
    years = [int(match) for match in re.findall(r"(\d+)\s*\+?\s*(?:years|year|ans|an)", text)]
    if not years:
        return None
    return max(years)


def score_job(job: dict[str, Any]) -> dict[str, Any]:
    title = str(job.get("title", ""))
    description = str(job.get("description", ""))
    location = str(job.get("location", ""))
    contract_type = str(job.get("contract_type", ""))
    seniority = str(job.get("seniority", ""))
    company = str(job.get("company", ""))
    url = str(job.get("url", ""))
    remote = bool(job.get("remote", False))

    haystack = f"{title} {description} {contract_type} {seniority}".lower()
    location_lc = location.lower()
    contract_lc = contract_type.lower()

    breakdown: dict[str, int] = {
        "location": 0,
        "stack": 0,
        "seniority": 0,
        "contract_type": 0,
        "company_quality": 0,
    }
    reasons: list[str] = []

    # Location score (0-25)
    france_match = _contains_any(
        location_lc,
        ("france", "paris", "lyon", "lille", "marseille", "toulouse", "bordeaux", "nantes", "rennes", "fr"),
    )
    if france_match or remote:
        breakdown["location"] = LOCATION_MAX
        reasons.append("Location matches France or remote-FR preference.")
    else:
        reasons.append("Location appears outside France.")

    # Stack score (0-35)
    stack_score = 0
    if _contains_any(haystack, ("python",)):
        stack_score += 15
    if _contains_any(haystack, ("django", "flask", "fastapi")):
        stack_score += 10
    if _contains_any(haystack, ("javascript", "react", "node", "web", "frontend", "full stack", "fullstack")):
        stack_score += 10
    stack_score = min(stack_score, STACK_MAX)
    breakdown["stack"] = stack_score
    reasons.append(f"Stack match score: {stack_score}/{STACK_MAX}.")

    # Seniority score (0-20)
    max_years = _extract_max_years(haystack)
    if max_years is not None and max_years > 2:
        breakdown["seniority"] = 0
        reasons.append("Role asks for more than 2 years of experience.")
    elif _contains_any(haystack, ("intern", "internship", "stage", "alternance", "junior")):
        breakdown["seniority"] = SENIORITY_MAX
        reasons.append("Role targets intern or junior profiles.")
    else:
        breakdown["seniority"] = 8
        reasons.append("Seniority level is not clearly internship-focused.")

    # Contract type score (0-10)
    if _contains_any(contract_lc + " " + haystack, ("stage", "alternance", "intern", "internship")):
        breakdown["contract_type"] = CONTRACT_MAX
        reasons.append("Contract type matches internship expectations.")
    elif _contains_any(contract_lc + " " + haystack, ("cdd",)):
        breakdown["contract_type"] = 4
        reasons.append("CDD detected, but internship signal is weak.")
    else:
        reasons.append("Contract type not explicit for internship.")

    # Company quality signal (0-10)
    quality = 0
    if company and company.lower() != "unknown":
        quality += 4
    if url.startswith("http"):
        quality += 3
    if len(description) >= 180:
        quality += 3
    breakdown["company_quality"] = min(quality, QUALITY_MAX)
    reasons.append(f"Company quality signal: {breakdown['company_quality']}/{QUALITY_MAX}.")

    total = sum(breakdown.values())
    total = max(0, min(100, total))

    result = ScoreResult(score=total, reasons=reasons, breakdown=breakdown)
    return result.model_dump()
