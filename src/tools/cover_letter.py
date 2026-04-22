from __future__ import annotations

from datetime import date
import logging
from typing import Any

from src.config import get_settings
from src.models import Job

LOGGER = logging.getLogger(__name__)


def _extract_response_text(response: Any) -> str | None:
    direct_text = getattr(response, "text", None)
    if isinstance(direct_text, str) and direct_text.strip():
        return direct_text.strip()

    candidates = getattr(response, "candidates", None)
    if not isinstance(candidates, list):
        return None

    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) if content is not None else None
        if not isinstance(parts, list):
            continue
        chunks: list[str] = []
        for part in parts:
            text = getattr(part, "text", None)
            if isinstance(text, str) and text.strip():
                chunks.append(text.strip())
        if chunks:
            return "\n\n".join(chunks)

    return None


def _build_prompt(job: Job, tone: str) -> str:
    return (
        "Write a concise internship cover letter in the language of the job posting.\n"
        f"Tone: {tone}.\n"
        "Do not invent experience or facts.\n"
        f"Job title: {job.title}\n"
        f"Company: {job.company}\n"
        f"Location: {job.location}\n"
        f"Description: {job.description[:2400]}\n"
        "Structure: greeting, short motivation, technical fit, closing."
    )


def _generate_with_gemini(job: Job, tone: str) -> str | None:
    settings = get_settings()
    if not settings.gemini_api_key:
        return None

    try:
        from google import genai
    except Exception as exc:
        LOGGER.warning("google-genai import failed: %s", exc)
        return None

    prompt = _build_prompt(job, tone)

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_pro_model,
            contents=prompt,
        )
    except Exception as exc:
        LOGGER.warning("Gemini generation failed: %s", exc)
        return None

    return _extract_response_text(response)


def _fallback_cover_letter(job: Job, tone: str) -> str:
    today = date.today().isoformat()
    return "\n".join(
        [
            f"Date: {today}",
            "",
            "Subject: Internship application",
            "",
            f"Dear Hiring Team at {job.company},",
            "",
            (
                "I am applying for the position of "
                f"{job.title} in {job.location}. I am currently focused on Python and web "
                "development and I am looking for an internship where I can contribute and learn quickly."
            ),
            "",
            (
                "From this role description, I identified strong alignment with backend and web "
                "development topics. I can support implementation, testing, and iteration with a "
                f"{tone} communication style and a practical mindset."
            ),
            "",
            "I would be glad to discuss how my profile can support your team.",
            "",
            "Sincerely,",
            "Your Name",
            f"Reference job link: {job.url}",
        ]
    )


def generate_cover_letter(job: dict[str, Any], tone: str = "professional") -> str:
    settings = get_settings()
    job_model = Job.from_payload(job)

    content = _generate_with_gemini(job_model, tone=tone)
    if not content:
        content = _fallback_cover_letter(job_model, tone=tone)

    settings.output_dir.mkdir(parents=True, exist_ok=True)
    out_path = settings.output_dir / f"cover_letter_{job_model.id}.md"
    out_path.write_text(content.strip() + "\n", encoding="utf-8")

    return out_path.relative_to(settings.root_dir).as_posix()
