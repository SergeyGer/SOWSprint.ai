"""Safe export of configuration into public artifacts (AI-REPAIR-01 Phase 3, P0).

Public reports may name the models, providers and retrieval parameters that produced a run. They must never carry
credentials, password hashes, auth user records, session secrets or identifiers of external systems. Exporting is
therefore an explicit allow-list: a field is published only when its name appears here.
"""

from __future__ import annotations

#: Configuration fields that may appear in a public report (names only, no values).
PUBLIC_CONFIG_ALLOWLIST: frozenset[str] = frozenset({
    "app_name", "artifact_kinds", "chunk_overlap", "chunk_size", "chunker", "critic_model", "critic_provider",
    "default_brief_file", "default_jurisdiction", "default_reviewer", "dry_run_integrations", "embedding_dim",
    "embedding_model", "embedding_provider", "fast_model", "llm_provider", "log_json", "log_level",
    "max_critic_retries", "max_retries", "project_start", "qdrant_collection", "reasoning_model",
    "rerank_model", "rerank_provider", "retrieval_final_k", "retrieval_top_k", "rrf_k", "session_budget_usd",
    "temperature", "tracing_enabled", "vector_backend", "whisper_model", "whisper_provider",
})

#: Names that must never appear in a public artifact, even if someone extends the allow-list by mistake.
FORBIDDEN_PUBLIC_KEYS: frozenset[str] = frozenset({
    "auth_users", "password", "password_hash", "passwd", "session_secret", "auth_secret", "secret_key",
    "jira_api_token", "jira_email", "jira_base_url", "notion_api_key", "notion_parent_page_id",
    "openai_api_key", "anthropic_api_key", "api_key", "token", "credentials",
})


def public_config(config: dict) -> dict:
    """Return only allow-listed configuration fields; forbidden keys are dropped even if allow-listed."""
    return {
        key: value
        for key, value in config.items()
        if key in PUBLIC_CONFIG_ALLOWLIST and key not in FORBIDDEN_PUBLIC_KEYS
    }
