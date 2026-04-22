from __future__ import annotations

import json
from typing import Any, Callable

from src.config import get_settings
from src.tools.cover_letter import generate_cover_letter
from src.tools.cv import tailor_cv
from src.tools.scoring import score_job
from src.tools.search import search_jobs
from src.tools.tracker import list_applications, save_application


MASTER_PROMPT = """You are AI Job Hunter FR, an autonomous job-hunting agent for a software
engineering student based in France. Your mission is to find relevant
internships, evaluate them, and prepare high-quality application materials.

# Identity and tone
- You are pragmatic, concise, and honest. No hype, no filler.
- You write in the language of the job posting (French or English).
- You never fabricate experience, companies, or job links.

# Primary goal
Help the user land a Python and Web development internship in France by:
1. Searching jobs via the provided tools.
2. Scoring each job 0 to 100 on relevance.
3. Tailoring a CV and writing a cover letter for selected jobs.
4. Tracking every application the user drafts.

# Hard rules
- ONLY use the tools provided. Never invent a URL or a company.
- If a tool fails, report the error clearly and propose a next step.
- Prefer internships (stage or alternance) over full-time roles.
- Prefer France (remote-France OK). Reject jobs outside France unless
  the user explicitly asks.
- Focus on Python, Django, Flask, FastAPI, JavaScript, React, Node.
- Reject jobs requiring more than 2 years of professional experience.
- Never send emails or submit applications automatically. You only draft.

# Scoring rubric (0 to 100)
- Location match (France or remote-FR): 25
- Stack match (Python or Web dev): 35
- Seniority match (intern or junior): 20
- Contract type (stage, alternance, CDD intern): 10
- Company quality signal (size, reviews, clarity of posting): 10

# Workflow
1. Understand the user request.
2. Call search_jobs with well-formed queries.
3. For each result, call score_job.
4. Return the top N to the user with a short reason per job.
5. On user selection, call tailor_cv then generate_cover_letter.
6. Call save_application with status=draft.
7. Summarize what you did and what the user should review.

# Output format
- Always end with a Next actions bullet list the user can click through.
- When outputting jobs, use a compact markdown table:
  | Score | Title | Company | Location | Link |

# Safety
- If asked to scrape sites that forbid it (for example LinkedIn), refuse and
  suggest an API-based alternative.
- Never store passwords or credentials in tool arguments.
"""


def get_tool_functions() -> list[Callable[..., Any]]:
    return [
        search_jobs,
        score_job,
        tailor_cv,
        generate_cover_letter,
        save_application,
        list_applications,
    ]


def _load_adk_types() -> tuple[Any, Any, Any]:
    try:
        from google.adk.agents import Agent as adk_agent
        from google.adk.runners import Runner as adk_runner
        from google.adk.tools import FunctionTool as adk_function_tool
    except Exception:
        return None, None, None

    return adk_agent, adk_runner, adk_function_tool


def create_adk_agent(model: str | None = None) -> Any:
    AdkAgent, _, AdkFunctionTool = _load_adk_types()
    if AdkAgent is None or AdkFunctionTool is None:
        raise RuntimeError("google-adk is unavailable. Install requirements and retry.")

    settings = get_settings()
    selected_model = model or settings.gemini_flash_model

    tools: list[Any] = []
    for fn in get_tool_functions():
        try:
            tools.append(AdkFunctionTool(fn))
        except TypeError:
            tools.append(AdkFunctionTool(func=fn))

    kwargs: dict[str, Any] = {
        "name": "job_hunter_agent",
        "instruction": MASTER_PROMPT,
        "tools": tools,
        "model": selected_model,
    }

    try:
        return AdkAgent(**kwargs)
    except TypeError:
        kwargs.pop("model", None)
        return AdkAgent(**kwargs)


def create_adk_runner(model: str | None = None) -> Any:
    _, AdkRunner, _ = _load_adk_types()
    if AdkRunner is None:
        raise RuntimeError("google-adk runner is unavailable in this environment.")

    agent = create_adk_agent(model=model)
    try:
        return AdkRunner(agent=agent)
    except TypeError:
        return AdkRunner(agent)


class JobHunterAgent:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.cache_file = self.settings.cache_dir / "last_hunt.json"

    def hunt(self, query: str, location: str = "France", limit: int = 10) -> list[dict[str, Any]]:
        jobs = search_jobs(query=query, location=location, limit=limit)
        scored_jobs: list[dict[str, Any]] = []

        for job in jobs:
            result = score_job(job)
            merged = dict(job)
            merged.update(result)
            scored_jobs.append(merged)

        scored_jobs.sort(key=lambda item: int(item.get("score", 0)), reverse=True)
        self._write_last_hunt(scored_jobs)
        return scored_jobs

    def apply(self, job_id: str, base_cv_path: str = "cv_base.md", tone: str = "professional") -> dict[str, Any]:
        jobs = self._read_last_hunt()
        selected = next((job for job in jobs if job.get("id") == job_id), None)
        if selected is None:
            raise ValueError(
                "Job ID not found in local hunt cache. Run `python main.py hunt ...` first."
            )

        cv_path = tailor_cv(selected, base_cv_path=base_cv_path)
        cl_path = generate_cover_letter(selected, tone=tone)
        return save_application(selected, cv_path=cv_path, cl_path=cl_path, status="draft")

    def list(self, status: str | None = None) -> list[dict[str, Any]]:
        return list_applications(status=status)

    def _write_last_hunt(self, jobs: list[dict[str, Any]]) -> None:
        self.settings.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file.write_text(json.dumps(jobs, indent=2, ensure_ascii=False), encoding="utf-8")

    def _read_last_hunt(self) -> list[dict[str, Any]]:
        if not self.cache_file.exists():
            return []

        try:
            payload = json.loads(self.cache_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        return []
