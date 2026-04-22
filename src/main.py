from __future__ import annotations

from typing import Any

import typer
from rich.console import Console
from rich.table import Table

from src.agent import JobHunterAgent

app = typer.Typer(help="AI Job Hunter FR CLI")
console = Console()


def _render_jobs_table(jobs: list[dict[str, Any]]) -> None:
    table = Table(title="Scored internship jobs")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Score", style="green", justify="right")
    table.add_column("Title", style="bold")
    table.add_column("Company")
    table.add_column("Location")
    table.add_column("Link")

    for job in jobs:
        url = str(job.get("url", ""))
        short_url = url if len(url) <= 70 else f"{url[:67]}..."
        table.add_row(
            str(job.get("id", "")),
            str(job.get("score", 0)),
            str(job.get("title", "")),
            str(job.get("company", "")),
            str(job.get("location", "")),
            short_url,
        )

    console.print(table)


@app.command()
def hunt(
    query: str = typer.Argument(..., help="Job query, for example: Python internship Paris"),
    location: str = typer.Option("France", "--location", "-l", help="Preferred location"),
    limit: int = typer.Option(10, "--limit", "-n", min=1, max=50, help="Maximum number of jobs"),
) -> None:
    agent = JobHunterAgent()
    jobs = agent.hunt(query=query, location=location, limit=limit)

    if not jobs:
        console.print("No jobs found for this query.")
        return

    _render_jobs_table(jobs)
    console.print("\nNext actions:")
    console.print("- Run: python main.py apply <job_id>")
    console.print("- Run: python main.py list --status draft")


@app.command()
def apply(
    job_id: str = typer.Argument(..., help="Job ID from the hunt output"),
    base_cv_path: str = typer.Option("cv_base.md", "--base-cv-path", help="Path to your base CV markdown file"),
    tone: str = typer.Option("professional", "--tone", help="Cover letter tone"),
) -> None:
    agent = JobHunterAgent()

    try:
        result = agent.apply(job_id=job_id, base_cv_path=base_cv_path, tone=tone)
    except Exception as exc:
        console.print(f"Application draft failed: {exc}")
        raise typer.Exit(code=1)

    console.print("Draft application created.")
    console.print(f"- Job: {result.get('title')} ({result.get('id')})")
    console.print(f"- CV: {result.get('cv_path')}")
    console.print(f"- Cover letter: {result.get('cl_path')}")
    console.print(f"- Status: {result.get('status')}")


@app.command("list")
def list_command(
    status: str | None = typer.Option(None, "--status", help="Optional status filter, for example: draft"),
) -> None:
    agent = JobHunterAgent()
    rows = agent.list(status=status)

    if not rows:
        console.print("No applications found.")
        return

    table = Table(title="Tracked applications")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Score", style="green", justify="right")
    table.add_column("Title", style="bold")
    table.add_column("Company")
    table.add_column("Status")
    table.add_column("Created at")

    for item in rows:
        table.add_row(
            str(item.get("id", "")),
            str(item.get("score", 0)),
            str(item.get("title", "")),
            str(item.get("company", "")),
            str(item.get("status", "")),
            str(item.get("created_at", "")),
        )

    console.print(table)


if __name__ == "__main__":
    app()
