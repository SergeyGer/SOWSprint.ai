"""Shared pytest fixtures.

Two design rules keep this suite fast and deterministic:

* **No network, ever.** Every fixture resolves to the offline adapters and the
  in-process vector store, so the suite runs identically on a laptop, in CI and inside
  the container.
* **Small by default.** Tests that do not exercise corpus breadth use a compact
  hand-built corpus (``mini_pipeline``); only the tests that genuinely depend on corpus
  scale use the full bundled dataset, and that pipeline is session-scoped so ingestion
  happens once.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from sowsprint.config import Settings, VectorBackend, reset_settings_cache
from sowsprint.rag.embeddings import HashEmbedder
from sowsprint.rag.ingest import ingest_corpus, load_corpus, load_corpus_from_directory
from sowsprint.rag.pipeline import RagPipeline
from sowsprint.rag.store import build_store

# --------------------------------------------------------------------------------------
# Test isolation for working SQLite stores and rendered artefacts (Phase 5.14A)
# --------------------------------------------------------------------------------------
#
# The full suite must never touch the developer's or the protected checkout's working
# stores.  Production defaults live in ``data/``; before this block was added a handful of
# tests that built ``Settings()`` without an explicit ``state_store_url`` wrote into
# ``data/runs.db`` and ``data/checkpoints.db`` (the Phase 5.13C incident).  Isolation is
# therefore systemic: every test gets fresh temporary store paths through the environment,
# artifacts are redirected to a temporary directory, and a hard guard rejects any direct
# non-read-only SQLite connection to a protected working store while a test is running.

_REPO_ROOT = Path(__file__).resolve().parents[1]
_PROTECTED_STORES = {
    (_REPO_ROOT / "data" / name).resolve()
    for name in (
        "runs.db",
        "checkpoints.db",
        "clarifications.db",
        "review_workflow.db",
        "provisioning.db",
        "review_decisions.db",
        "scenario_b_live/runs.db",
        "scenario_b_live/clarifications.db",
        "scenario_b_live/review_workflow.db",
        "scenario_b_live/provisioning.db",
        "workspace-5.15c/runs.db",
        "workspace-5.15c/clarifications.db",
        "workspace-5.15c/review_workflow.db",
        "workspace-5.15c/provisioning.db",
        "workspace-5.15c/checkpoints.db",
        "workspace-5.16d/real/runs.db",
        "workspace-5.16d/real/clarifications.db",
        "workspace-5.16d/real/review_workflow.db",
        "workspace-5.16d/real/provisioning.db",
        "workspace-5.16d/real/checkpoints.db",
        "workspace-5.16d/synthetic/runs.db",
        "workspace-5.16d/synthetic/clarifications.db",
        "workspace-5.16d/synthetic/review_workflow.db",
        "workspace-5.16d/synthetic/provisioning.db",
        "workspace-5.16d/synthetic/checkpoints.db",
    )
}
_SESSION_STORE_ROOT: Path | None = None
_ORIGINAL_ENV: dict[str, str] = {}
_ORIGINAL_ENV_FILE: Any = None
_ORIGINAL_SQLITE_CONNECT: Any = None
_ORIGINAL_DBAPI_CONNECT: Any = None
_ORIGINAL_ARTIFACT_BINDINGS: dict[tuple[str, str], Any] = {}


def _store_environment(root: Path) -> dict[str, str]:
    """Environment variables that point every default store at a temporary directory."""
    root.mkdir(parents=True, exist_ok=True)
    return {
        "SOWSPRINT_STATE_STORE_URL": f"sqlite:///{root / 'runs.db'}",
        "SOWSPRINT_CHECKPOINT_URL": f"sqlite:///{root / 'checkpoints.db'}",
        "SOWSPRINT_CLARIFICATION_DB": str(root / "clarifications.db"),
        "SOWSPRINT_REVIEW_DB": str(root / "review_workflow.db"),
        "SOWSPRINT_PROVISIONING_DB": str(root / "provisioning.db"),
        # Phase 5.15C: the Workspace resolves its Scenario B stores through this root.
        "SOWSPRINT_WORKSPACE_STORE_ROOT": str(root / "scenario-b-workspace"),
    }


def _redirect_artifacts(root: Path) -> None:
    """Send rendered artifacts and BM25 statistics to the temporary session directory."""
    from sowsprint import config as application_config

    artifacts = root / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    _ORIGINAL_ARTIFACT_BINDINGS.setdefault(
        ("sowsprint.config", "ARTIFACT_DIR"), application_config.ARTIFACT_DIR
    )
    application_config.ARTIFACT_DIR = artifacts
    for module_name, module in list(sys.modules.items()):
        if module_name != "sowsprint" and not module_name.startswith("sowsprint."):
            continue
        if hasattr(module, "ARTIFACT_DIR"):
            _ORIGINAL_ARTIFACT_BINDINGS.setdefault(
                (module_name, "ARTIFACT_DIR"), module.ARTIFACT_DIR
            )
            module.ARTIFACT_DIR = artifacts
        if hasattr(module, "BM25_STATS_PATH"):
            _ORIGINAL_ARTIFACT_BINDINGS.setdefault(
                (module_name, "BM25_STATS_PATH"), module.BM25_STATS_PATH
            )
            module.BM25_STATS_PATH = artifacts / "bm25_stats.json"


def _sqlite_target(database: Any, *, uri: bool) -> tuple[Path | None, bool]:
    """Return ``(resolved_path, read_only)`` for a ``sqlite3.connect`` argument."""
    if isinstance(database, bytes):
        text = database.decode("utf-8", "surrogateescape")
    else:
        try:
            text = os.fspath(database)
        except TypeError:
            text = str(database)
    if text in ("", ":memory:"):
        return None, True
    if uri and text.startswith("file:"):
        parsed = urlsplit(text)
        path_text = unquote(parsed.path)
        if parsed.netloc and parsed.netloc not in ("", "localhost"):
            path_text = f"//{parsed.netloc}{path_text}"
        target = Path(path_text).expanduser()
        read_only = parse_qs(parsed.query).get("mode") == ["ro"]
    else:
        target = Path(text).expanduser()
        read_only = False
    if not target.is_absolute():
        target = Path.cwd() / target
    return target.resolve(), read_only


def _guarded_connect(original: Callable[..., sqlite3.Connection]) -> Callable[..., sqlite3.Connection]:
    def connect(database: Any, *args: Any, **kwargs: Any) -> sqlite3.Connection:
        current_test = os.environ.get("PYTEST_CURRENT_TEST", "")
        if current_test:
            uri = bool(kwargs.get("uri", False))
            if not uri and len(args) >= 7:
                uri = bool(args[6])
            target, read_only = _sqlite_target(database, uri=uri)
            if target is not None and target in _PROTECTED_STORES and not read_only:
                relative = target.relative_to(_REPO_ROOT).as_posix()
                raise RuntimeError(
                    "test isolation guard blocked a read-write SQLite connection to the "
                    f"protected working store {relative} during {current_test}. Use the "
                    "temporary Settings/env paths or an explicit mode=ro URI for read-only "
                    "inspection."
                )
        return original(database, *args, **kwargs)

    return connect


def _install_sqlite_guard() -> None:
    global _ORIGINAL_SQLITE_CONNECT, _ORIGINAL_DBAPI_CONNECT
    if _ORIGINAL_SQLITE_CONNECT is None:
        _ORIGINAL_SQLITE_CONNECT = sqlite3.connect
        _ORIGINAL_DBAPI_CONNECT = sqlite3.dbapi2.connect
    guarded = _guarded_connect(_ORIGINAL_SQLITE_CONNECT)
    sqlite3.connect = guarded
    sqlite3.dbapi2.connect = guarded


def _remove_test_environment() -> None:
    for key in list(os.environ):
        if key.startswith("SOWSPRINT_"):
            os.environ.pop(key)


def pytest_configure(config: pytest.Config) -> None:
    """Isolate stores/artifacts and install the write guard before test collection."""
    global _SESSION_STORE_ROOT, _ORIGINAL_ENV_FILE
    if not _ORIGINAL_ENV:
        _ORIGINAL_ENV.update(
            {key: value for key, value in os.environ.items() if key.startswith("SOWSPRINT_")}
        )
    # Browser-driving tests must never reach a live demo/audit server that runs against the
    # protected stores.  These two opt-in URLs are removed before module import so such
    # tests stay skipped unless explicitly reworked to use an isolated server.
    os.environ.pop("SOWSPRINT_DEMO_URL", None)
    os.environ.pop("SOWSPRINT_AUDIT_URL", None)
    # Drop ambient store credentials/URLs so a module-level Settings() cannot point at
    # production, then install the temporary session defaults.
    for key in (
        "SOWSPRINT_STATE_STORE_URL",
        "SOWSPRINT_CHECKPOINT_URL",
        "SOWSPRINT_CLARIFICATION_DB",
        "SOWSPRINT_REVIEW_DB",
        "SOWSPRINT_PROVISIONING_DB",
    ):
        os.environ.pop(key, None)
    _SESSION_STORE_ROOT = Path(tempfile.mkdtemp(prefix="sowsprint-pytest-session-"))
    os.environ.update(_store_environment(_SESSION_STORE_ROOT))
    _ORIGINAL_ENV_FILE = Settings.model_config.get("env_file")
    Settings.model_config["env_file"] = None
    _redirect_artifacts(_SESSION_STORE_ROOT)
    _install_sqlite_guard()
    reset_settings_cache()


def pytest_unconfigure(config: pytest.Config) -> None:
    """Restore the process environment and SQLite entry point after the session."""
    global _SESSION_STORE_ROOT, _ORIGINAL_ENV_FILE, _ORIGINAL_SQLITE_CONNECT, _ORIGINAL_DBAPI_CONNECT
    if _ORIGINAL_SQLITE_CONNECT is not None:
        sqlite3.connect = _ORIGINAL_SQLITE_CONNECT
        sqlite3.dbapi2.connect = _ORIGINAL_DBAPI_CONNECT
    _remove_test_environment()
    os.environ.update(_ORIGINAL_ENV)
    Settings.model_config["env_file"] = _ORIGINAL_ENV_FILE
    reset_settings_cache()
    # Restore artifact bindings captured at collection time (the test process may be
    # reused by an in-process pytest run).
    from sowsprint import config as application_config

    for (module_name, attribute), value in _ORIGINAL_ARTIFACT_BINDINGS.items():
        if module_name == "sowsprint.config":
            setattr(application_config, attribute, value)
        else:
            module = sys.modules.get(module_name)
            if module is not None and hasattr(module, attribute):
                setattr(module, attribute, value)
    _ORIGINAL_ARTIFACT_BINDINGS.clear()
    _ORIGINAL_SQLITE_CONNECT = None
    _ORIGINAL_DBAPI_CONNECT = None
    _ORIGINAL_ENV.clear()
    _ORIGINAL_ENV_FILE = None
    _SESSION_STORE_ROOT = None


# --------------------------------------------------------------------------------------
# Hermetic configuration
# --------------------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _isolate_settings(tmp_path: Path) -> Iterator[None]:
    """Re-neutralise the environment and give every test its own temporary stores.

    The session-scoped fixture below strips ambient ``SOWSPRINT_*`` variables once, but
    that is not sufficient: importing ``app`` — which any test touching the Chainlit
    layer will do — calls ``load_dotenv()`` and puts the developer's real ``.env`` back
    into ``os.environ`` for the remainder of the process. Five unrelated tests then fail
    against live credentials, and the cause is nowhere near the symptom.

    Cheaper and far more obvious than debugging that twice.

    The temporary store paths are also re-applied after the strip: anything that builds
    ``Settings()`` or a default store during the test therefore writes under
    ``tmp_path`` rather than under the checkout's protected ``data/`` directory.
    """
    stripped = {
        key: os.environ.pop(key) for key in list(os.environ) if key.startswith("SOWSPRINT_")
    }
    reset_settings_cache()
    os.environ.update(_store_environment(tmp_path / "sowsprint-stores"))
    try:
        yield
    finally:
        _remove_test_environment()
        os.environ.update(stripped)
        reset_settings_cache()


@pytest.fixture(autouse=True, scope="session")
def _hermetic_settings() -> Iterator[None]:
    """Stop the developer's environment from influencing test outcomes.

    ``Settings`` reads a ``.env`` file from the working directory and honours ambient
    ``SOWSPRINT_*`` variables. Without this fixture, adding a local ``.env`` silently
    changes what the suite asserts — which is exactly what happened the first time this
    project gained one: ``SOWSPRINT_CRITIC_PROVIDER=openai`` in a developer's file made
    provider-resolution tests fail for reasons unrelated to the code.

    Both sources are neutralised for the session and restored afterwards.
    """
    original_env_file = Settings.model_config.get("env_file")
    saved_variables = {
        key: os.environ.pop(key) for key in list(os.environ) if key.startswith("SOWSPRINT_")
    }
    Settings.model_config["env_file"] = None
    reset_settings_cache()
    try:
        yield
    finally:
        Settings.model_config["env_file"] = original_env_file
        os.environ.update(saved_variables)
        reset_settings_cache()


@pytest.fixture(autouse=True, scope="session")
def _isolated_session_stores(_hermetic_settings: None) -> Iterator[None]:
    """Re-apply the session-level temporary store environment after hermetic stripping."""
    assert _SESSION_STORE_ROOT is not None
    os.environ.update(_store_environment(_SESSION_STORE_ROOT))
    reset_settings_cache()
    try:
        yield
    finally:
        reset_settings_cache()


# --------------------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------------------


@pytest.fixture
def settings() -> Settings:
    """Offline, in-memory settings with a small embedding dimension for speed."""
    return Settings(
        vector_backend=VectorBackend.MEMORY,
        embedding_provider="hash",
        rerank_provider="heuristic",
        llm_provider="mock",
        embedding_dim=128,
        dry_run_integrations=True,
        session_budget_usd=2.50,
        chunk_size=600,
        chunk_overlap=80,
        retrieval_top_k=12,
        retrieval_final_k=4,
        log_json=False,
    )


@pytest.fixture(scope="session")
def full_settings() -> Settings:
    """Session-scoped settings used for corpus-scale retrieval tests."""
    return Settings(
        vector_backend=VectorBackend.MEMORY,
        embedding_provider="hash",
        rerank_provider="heuristic",
        llm_provider="mock",
        embedding_dim=256,
        dry_run_integrations=True,
        log_json=False,
    )


# --------------------------------------------------------------------------------------
# Corpora
# --------------------------------------------------------------------------------------

#: Four entries chosen so every retrieval assertion is unambiguous: exactly one EU and
#: one US entry per topic, with deliberately non-overlapping vocabulary.
MINI_CORPUS: list[dict] = [
    {
        "id": "eu-gdpr-breach-notification",
        "jurisdiction": "EU",
        "source": "CUAD v1 — Data Processing Agreement, cl. 4.2 (adapted)",
        "doc_type": "regulation",
        "title": "Personal data breach notification duty",
        "text": (
            "The processor shall notify the controller without undue delay and no later "
            "than 48 hours after becoming aware of a personal data breach affecting data "
            "subjects in the European Union. The notification shall describe the nature of "
            "the breach, the categories and approximate number of data subjects concerned, "
            "the likely consequences, and the measures taken or proposed to address it. "
            "Where notification to the supervisory authority is required, the controller "
            "shall provide the reasoning for any delay beyond seventy-two hours."
        ),
        "tags": ["gdpr", "breach", "notification", "supervisory authority"],
        "risk_level": "high",
    },
    {
        "id": "eu-aiact-high-risk-obligations",
        "jurisdiction": "EU",
        "source": "Pile of Law — EU AI Act Article 6 (adapted)",
        "doc_type": "regulation",
        "title": "High-risk AI system provider obligations",
        "text": (
            "Providers of high-risk artificial intelligence systems shall establish and "
            "maintain a risk management system throughout the lifecycle, draw up technical "
            "documentation before placing the system on the market, implement human "
            "oversight measures, and keep automatically generated logs for traceability. "
            "The classification of a system as high-risk under the EU AI Act depends on its "
            "intended purpose and on whether it operates as a safety component of a "
            "regulated product."
        ),
        "tags": ["ai act", "high-risk", "oversight", "transparency"],
        "risk_level": "high",
    },
    {
        "id": "us-ccpa-opt-out-rights",
        "jurisdiction": "US",
        "source": "Pile of Law — Cal. Civ. Code § 1798.120 (adapted)",
        "doc_type": "statute",
        "title": "California consumer opt-out and sale restrictions",
        "text": (
            "A business shall not sell or share the personal information of a California "
            "consumer who has opted out, and shall provide a clear and conspicuous notice of "
            "the right to opt out. The business shall honour opt-out preference signals sent "
            "by a platform, browser or extension. A service provider receiving personal "
            "information under the CCPA as amended by the CPRA shall not retain, use or "
            "disclose it for any purpose other than the business purposes specified in the "
            "contract."
        ),
        "tags": ["ccpa", "cpra", "privacy", "opt-out"],
        "risk_level": "high",
    },
    {
        "id": "us-delaware-board-authority",
        "jurisdiction": "US",
        "source": "Pile of Law — 8 Del. C. § 141(a) (adapted)",
        "doc_type": "statute",
        "title": "Delaware board management authority and fiduciary duties",
        "text": (
            "The business and affairs of every corporation organised under the Delaware "
            "General Corporation Law shall be managed by or under the direction of a board "
            "of directors. Directors owe fiduciary duties of care and loyalty to the "
            "corporation and its stockholders, and a transaction with an interested director "
            "requires either disinterested director approval or approval by a majority of "
            "the disinterested shares outstanding to fall within the safe harbour."
        ),
        "tags": ["delaware", "dgcl", "fiduciary", "board"],
        "risk_level": "medium",
    },
]


@pytest.fixture(scope="session")
def mini_corpus() -> list[dict]:
    return [dict(entry) for entry in MINI_CORPUS]


@pytest.fixture
def mini_pipeline(settings: Settings, mini_corpus: list[dict]) -> RagPipeline:
    """A pipeline indexed over the compact corpus, ready for retrieval."""
    store = build_store(settings, backend=VectorBackend.MEMORY)
    stats, encoder, store, embedder = ingest_corpus(
        store=store, settings=settings, entries=mini_corpus
    )
    pipeline = RagPipeline(settings, store=store, auto_ingest=False)
    pipeline.bm25 = encoder
    pipeline.embedder = embedder
    pipeline.retriever.store = store
    pipeline.retriever.bm25 = encoder
    pipeline.retriever.embedder = embedder
    pipeline._ingest_stats = stats
    return pipeline


def build_stable_pipeline(settings: Settings) -> RagPipeline:
    """Build a pipeline over the stable pre-Phase-5.10 corpus.

    The Phase 5.10 official-source overlay is an audited, separately tested evidence
    addition.  The graph integration tests exercise approval and artifact flow with the
    offline Legal/Critic clients; keeping their retrieval corpus stable keeps that test
    deterministic without changing production retrieval or any audit threshold.
    """
    entries = [
        *load_corpus(),
        *[
            entry
            for entry in load_corpus_from_directory()
            if str(entry.get("added_by") or "") != "Phase 5.10A"
        ],
    ]
    store = build_store(settings, backend=VectorBackend.MEMORY)
    stats, encoder, store, embedder = ingest_corpus(store=store, settings=settings, entries=entries)
    pipeline = RagPipeline(settings, store=store, auto_ingest=False)
    pipeline.bm25 = encoder
    pipeline.embedder = embedder
    pipeline.retriever.store = store
    pipeline.retriever.bm25 = encoder
    pipeline.retriever.embedder = embedder
    pipeline._ingest_stats = stats
    return pipeline


@pytest.fixture(scope="session")
def full_pipeline(full_settings: Settings) -> RagPipeline:
    """Session-scoped pipeline over the bundled + CUAD corpus, excluding the 5.10 overlay."""
    return build_stable_pipeline(full_settings)


# --------------------------------------------------------------------------------------
# Requirement samples
# --------------------------------------------------------------------------------------

DETAILED_BRIEF = """# Project Aurora Data Platform
Nordwind Logistics GmbH (Berlin) requires a customer analytics platform for our
operations organisation.

- Build a React dashboard used by 200 warehouse staff across 6 distribution centres
- Develop a Python FastAPI backend with PostgreSQL as the system of record
- Integrate with Salesforce for account data and SAP for shipment events
- Deliver GDPR-compliant audit logging that satisfies our Data Protection Officer

Budget: EUR 120k. Delivery within 12 weeks. Success means 40% faster monthly close.
The platform processes personal data of EU employees."""


@pytest.fixture
def detailed_brief() -> str:
    return DETAILED_BRIEF


@pytest.fixture
def vague_brief() -> str:
    return "We need some kind of AI thing for our sales team. Not sure about the details yet."


@pytest.fixture
def sample_evidence() -> str:
    """An evidence block in exactly the format ``RetrievedChunk.to_context_block`` emits."""
    return "\n\n".join(
        [
            "[1] Personal data breach notification duty (jurisdiction=EU) "
            "id=eu-gdpr-breach-notification\n"
            "The processor shall notify the controller without undue delay and no later "
            "than 48 hours after becoming aware of a personal data breach.",
            "[2] High-risk AI system provider obligations (jurisdiction=EU) "
            "id=eu-aiact-high-risk-obligations\n"
            "Providers of high-risk AI systems shall maintain technical documentation and "
            "implement human oversight.",
            "[3] Governing law and exclusive jurisdiction (jurisdiction=EU) "
            "id=eu-governing-law-ireland\n"
            "This agreement is governed by the laws of Ireland and the courts of Dublin "
            "have exclusive jurisdiction.",
        ]
    )


# --------------------------------------------------------------------------------------
# Misc
# --------------------------------------------------------------------------------------


@pytest.fixture
def hash_embedder(settings: Settings) -> HashEmbedder:
    return HashEmbedder(settings)


@pytest.fixture
def session_id() -> str:
    return "pytest-session"


# --------------------------------------------------------------------------------------
# Read-only access to saved local stores (Phase 5.14A)
# --------------------------------------------------------------------------------------


class _ReadOnlySQLiteDialect:
    """SQLite dialect that opens ``mode=ro`` and never runs schema creation."""

    placeholder = "?"

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        uri = self.path.expanduser().resolve().as_uri() + "?mode=ro&immutable=1"
        connection = sqlite3.connect(uri, uri=True, timeout=30.0)
        connection.row_factory = sqlite3.Row
        return connection


def _read_only_run_store(path: str | Path) -> Any:
    """A RunStore that can only read an existing saved database."""
    from sowsprint.storage.store import RunStore

    store = RunStore.__new__(RunStore)
    store._dialect = _ReadOnlySQLiteDialect(path)
    store._is_postgres = False
    return store


def _read_only_clarification_store(path: str | Path) -> Any:
    """A ClarificationStore that can only read an existing saved database."""
    from sowsprint.review.clarification_workflow import ClarificationStore

    store = ClarificationStore.__new__(ClarificationStore)
    store.path = str(path)
    store._lock = threading.Lock()
    store._db = _ReadOnlySQLiteDialect(path).connect()
    return store


def _read_only_checkpointer(path: str | Path) -> Any:
    """A LangGraph checkpoint saver bound to a read-only SQLite connection."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    return SqliteSaver(_ReadOnlySQLiteDialect(path).connect())


@pytest.fixture(scope="session")
def read_only_run_store() -> Callable[[str | Path], Any]:
    """Factory for read-only access to a saved RunStore (never writes) (Phase 5.14A)."""
    return _read_only_run_store


@pytest.fixture(scope="session")
def read_only_clarification_store() -> Callable[[str | Path], Any]:
    """Factory for read-only access to saved clarification rows (Phase 5.14A)."""
    return _read_only_clarification_store


@pytest.fixture(scope="session")
def read_only_checkpointer() -> Callable[[str | Path], Any]:
    """Factory for read-only access to saved checkpoints (Phase 5.14A)."""
    return _read_only_checkpointer
