from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import get_settings
from src.models import Job

KNOWN_KEYWORDS = (
    "python",
    "django",
    "flask",
    "fastapi",
    "javascript",
    "typescript",
    "react",
    "node",
    "sql",
    "docker",
    "aws",
    "azure",
    "git",
    "api",
    "backend",
    "frontend",
    "fullstack",
)


def _extract_keywords(text: str, limit: int = 8) -> list[str]:
    tokens = text.lower()
    found = [keyword for keyword in KNOWN_KEYWORDS if keyword in tokens]
    if not found:
        return ["python", "web development", "internship"]
    return found[:limit]


def tailor_cv(job: dict[str, Any], base_cv_path: str) -> str:
    settings = get_settings()
    job_model = Job.from_payload(job)

    base_path = Path(base_cv_path)
    if not base_path.is_absolute():
        base_path = settings.root_dir / base_path

    if not base_path.exists():
        raise FileNotFoundError(f"Base CV file not found: {base_path}")

    base_cv = base_path.read_text(encoding="utf-8")
    keywords = _extract_keywords(f"{job_model.title} {job_model.description}")

    generated_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    tailored = [
        f"# Tailored CV - {job_model.title}",
        "",
        f"Generated at: {generated_at}",
        f"Target company: {job_model.company}",
        f"Target location: {job_model.location}",
        f"Job link: {job_model.url}",
        "",
        "## Alignment keywords",
        *[f"- {kw}" for kw in keywords],
        "",
        "## Base CV content",
        "",
        base_cv,
        "",
    ]

    settings.output_dir.mkdir(parents=True, exist_ok=True)
    out_path = settings.output_dir / f"cv_{job_model.id}.md"
    out_path.write_text("\n".join(tailored), encoding="utf-8")

    return out_path.relative_to(settings.root_dir).as_posix()
