"""SQLite records must still be there after the process that wrote them exits."""

import os
import subprocess
import sys
from pathlib import Path

from app.database.session import resolve_sqlite_url

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_relative_sqlite_url_stays_inside_the_project() -> None:
    resolved = resolve_sqlite_url("sqlite:///./data/leadflow.sqlite3")
    assert resolved == "sqlite:///" + (PROJECT_ROOT / "data" / "leadflow.sqlite3").resolve().as_posix()


def test_crm_rows_survive_a_new_process(tmp_path: Path) -> None:
    database = tmp_path / "leadflow.sqlite3"
    url = "sqlite:///" + database.resolve().as_posix()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    env["OPENAI_API_KEY"] = ""
    env["MOCK_LLM"] = "true"
    env["LEADFLOW_STORAGE"] = "sqlite"
    env["DATABASE_URL"] = url

    writer = subprocess.run(
        [sys.executable, "-c", _WRITE, url],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert writer.returncode == 0, _redact(writer.stderr)
    lead_id = writer.stdout.strip()
    assert lead_id.startswith("lead_")

    reader = subprocess.run(
        [sys.executable, "-c", _READ, url, lead_id],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert reader.returncode == 0, _redact(reader.stderr)
    status, classification, company, events, activities = reader.stdout.strip().splitlines()
    assert status in {"SCORED", "HANDED_OVER"}
    assert classification in {"HOT", "WARM", "COLD", "REVIEW"}
    assert company == "Menon Foods"
    assert events == "1"
    assert int(activities) >= 1


def _redact(text: str) -> str:
    """Drop anything that looks like a key before a failed process is reported."""
    lines = []
    for line in text.splitlines():
        if "sk-" in line or "OPENAI_API_KEY" in line:
            lines.append("[redacted]")
        else:
            lines.append(line)
    return "\n".join(lines)


_WRITE = r"""
import sys

from app.config import Settings
from app.database.session import make_engine
from app.database.sqlite_repository import SqliteLeadRepository
from app.schemas.webhooks import WebsiteEnquiry
from app.services.normalization import normalize_website
from app.workflows.qualify import LeadWorkflow

url = sys.argv[1]
repository = SqliteLeadRepository(make_engine(url))
payload = WebsiteEnquiry.model_validate(
    {
        "event_id": "web_persist_1",
        "name": "Rohit Menon",
        "email": "rohit@menonfoods.in",
        "phone": "9845012345",
        "company": "Menon Foods",
        "location": "Kochi",
        "message": "We need an e-commerce website plus monthly SEO for our packaged-food brand.",
    }
)
lead, duplicate = repository.upsert_new(
    channel="website",
    event_id=payload.event_id,
    payload=payload.model_dump(mode="json"),
    source_timestamp=None,
    lead_factory=lambda: normalize_website(payload),
)
assert duplicate is False
LeadWorkflow(repository, Settings(_env_file=None)).qualify(lead.lead_id)
print(lead.lead_id)
"""

_READ = r"""
import sys

from app.database.session import make_engine
from app.database.sqlite_repository import SqliteLeadRepository

url, lead_id = sys.argv[1], sys.argv[2]
repository = SqliteLeadRepository(make_engine(url))
lead = repository.get_lead(lead_id)
outcome = repository.get_outcome(lead_id)
assert lead is not None and outcome is not None
print(lead.status.value)
print(outcome.score.classification)
print(outcome.qualification.company)
print(len(repository.list_events()))
print(len(repository.list_activities(lead_id)))
"""
