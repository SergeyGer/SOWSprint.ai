"""Public artifact export must not leak configuration secrets (#P0)."""

from __future__ import annotations

import json

from sowsprint.security.publish import FORBIDDEN_PUBLIC_KEYS, PUBLIC_CONFIG_ALLOWLIST, public_config


def test_public_config_is_an_allow_list_that_drops_secrets() -> None:
    config = {
        "llm_provider": "openai", "reasoning_model": "claude-haiku-5-5", "retrieval_top_k": 12,
        "auth_users": "admin:pbkdf2_sha256$...", "jira_email": "ops@example.test",
        "notion_parent_page_id": "00000000-0000", "session_secret": "x", "unknown_field": "dropped",
    }
    exported = public_config(config)
    assert exported == {"llm_provider": "openai", "reasoning_model": "claude-haiku-5-5", "retrieval_top_k": 12}
    assert not (set(exported) & FORBIDDEN_PUBLIC_KEYS)
    assert "auth_users" not in PUBLIC_CONFIG_ALLOWLIST


def test_published_attempt_records_contain_no_forbidden_fields_or_hash_markers() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "docs" / "fin-509"
    for path in sorted(root.glob("*.json")):
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
        for forbidden in FORBIDDEN_PUBLIC_KEYS:
            assert forbidden not in json.dumps(data.get("config", {})), f"{path.name} exports {forbidden}"
        assert "pbkdf2" not in text.lower() and "scrypt" not in text.lower(), f"{path.name} contains a password hash"
