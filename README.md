# AI Job Hunter FR

AI Job Hunter FR is a local Python CLI agent that finds internship roles in France,
scores each job, and generates draft application assets (tailored CV and cover letter).

## Scope (v0.1)

- Runtime: Python CLI with Typer
- Agent framework: Google ADK + Gemini-ready wiring
- Data storage: local `applications.json`
- Supported sources: Adzuna + RemoteOK (France Travail placeholder)
- No auto-apply, no LinkedIn scraping, no multi-user auth

## Quick start

1. Create and activate your virtual environment.
2. Install dependencies.
3. Create `.env` from `.env.example` and add your keys.
4. Run CLI commands.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python main.py --help
```

## CLI

```bash
python main.py hunt "Python internship Paris" --limit 10
python main.py apply <job_id>
python main.py list --status draft
```

After installing as a package, you can also use:

```bash
jobhunter hunt "Python internship Paris" --limit 10
jobhunter apply <job_id>
jobhunter list --status draft
```

## File layout

```text
ai-job-hunter/
|- .env.example
|- .gitignore
|- README.md
|- requirements.txt
|- pyproject.toml
|- main.py
|- cv_base.md
|- applications.json  (created/updated at runtime)
|- outputs/           (generated files)
|- src/
   |- __init__.py
   |- main.py
   |- agent.py
   |- config.py
   |- models.py
   |- tools/
      |- __init__.py
      |- search.py
      |- scoring.py
      |- cv.py
      |- cover_letter.py
      |- tracker.py
```

## Notes

- Keep `.env` and generated outputs private.
- Verify every generated letter before sending.
- The `apply` command uses jobs from the latest `hunt` run cache.
