"""SQLite engine helpers."""

from pathlib import Path
from threading import Lock

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

_guard = Lock()
_repositories: dict[str, object] = {}
_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def resolve_sqlite_url(url: str) -> str:
    """Anchor a relative SQLite path to the project directory.

    `sqlite:///./data/leadflow.sqlite3` otherwise follows the process working
    directory, so a restart from another folder would open a different file.
    """
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return url
    location = url[len(prefix) :]
    if location in {"", ":memory:"}:
        return url
    path = Path(location)
    if not path.is_absolute():
        path = _PROJECT_ROOT / path
    return prefix + path.resolve().as_posix()


def make_engine(url: str) -> Engine:
    """Open a SQLite (or other SQLAlchemy) URL and enable foreign keys for SQLite."""
    if url.startswith("sqlite"):
        url = resolve_sqlite_url(url)
    if url.startswith("sqlite:///"):
        location = url.removeprefix("sqlite:///")
        if location and location != ":memory:":
            Path(location).parent.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_connection: object, _record: object) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def ensure_follow_up_route_column(engine: Engine) -> None:
    """Add `route` to a follow-up table created before that column existed."""
    if engine.dialect.name != "sqlite":
        return
    with engine.connect() as connection:
        tables = {row[0] for row in connection.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))}
        if "follow_ups" not in tables:
            return
        columns = {row[1] for row in connection.execute(text("PRAGMA table_info(follow_ups)"))}
        if "route" in columns:
            return
        connection.execute(text("ALTER TABLE follow_ups ADD COLUMN route VARCHAR(16) DEFAULT ''"))
        connection.commit()


def sqlite_repository(url: str) -> object:
    """Return the process-wide repository for `url`, creating the schema once."""
    from app.database.sqlite_repository import SqliteLeadRepository

    with _guard:
        repository = _repositories.get(url)
        if repository is None:
            repository = SqliteLeadRepository(make_engine(resolve_sqlite_url(url)))
            _repositories[url] = repository
        return repository
