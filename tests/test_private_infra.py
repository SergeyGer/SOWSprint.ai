"""The public repository must not describe a deployment.

Two leaks happened before this check existed: a server address committed to a devcontainer script,
and a runbook written next to the code. Both were caught by a person noticing. These tests exist so
that the next one is caught by the build.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_private_infra.py"


def _module():
    name = "check_private_infra"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _public(*octets: int) -> str:
    """A public address, assembled rather than written.

    The checker scans this repository, so an address literal in its own test would fail it. The
    values are arbitrary: the rule is about shape, and any address outside the reserved ranges has
    the same shape.
    """
    return ".".join(str(octet) for octet in octets)


class TestAddresses:
    @pytest.mark.parametrize(
        "text",
        [
            f"deploy at {_public(8, 8, 8, 8)}",
            f"server {_public(45, 33, 32, 156)} answers",
            f"host: {_public(104, 18, 32, 7)}",
        ],
    )
    def test_a_public_address_is_flagged(self, text: str) -> None:
        assert _module().public_addresses(text)

    @pytest.mark.parametrize(
        "text",
        [
            "127.0.0.1", "0.0.0.0", "10.1.2.3", "172.16.5.4", "192.168.1.10",
            "198.51.100.7", "203.0.113.9", "192.0.2.44",
        ],
    )
    def test_placeholders_and_private_ranges_are_allowed(self, text: str) -> None:
        """A rule that flags localhost trains people to ignore it."""
        assert not _module().public_addresses(text)

    def test_a_version_string_is_not_an_address(self) -> None:
        assert not _module().public_addresses("python 3.11.4 and 2.39.0-1ubuntu8.12")

    def test_a_kernel_version_is_not_an_address(self) -> None:
        """Found in the baseline document: "6.18.58.1-microsoft-standard-WSL2".

        Four dotted numbers followed by a hyphen and a word is a version, not a host. The
        boundary is what separates them, and it took a false positive on our own prose to notice.
        """
        assert not _module().public_addresses("6.18.58.1-microsoft-standard-WSL2")

    def test_an_address_at_the_end_of_a_sentence_still_counts(self) -> None:
        """The fix must not open a hole where the common case is a trailing full stop."""
        assert _module().public_addresses(f"deployed at {_public(8, 8, 8, 8)}.")

    def test_a_clause_number_is_indistinguishable_by_shape(self) -> None:
        """Why the vendored corpus is exempt rather than the rule being weakened."""
        assert _module().public_addresses(f"clause {_public(11, 1, 1, 4)}")


class TestDocuments:
    def test_office_suffixes_are_recognised(self) -> None:
        suffixes = _module().OFFICE_SUFFIXES
        for suffix in (".docx", ".doc", ".xlsx", ".pptx", ".odt"):
            assert suffix in suffixes

    def test_the_repository_itself_is_clean(self) -> None:
        """The check runs against the real index, not a fixture."""
        assert _module().scan() == []

    def test_private_terms_are_outside_the_repository(self) -> None:
        """The checker cannot name a machine without publishing it."""
        terms_path = _module().PRIVATE_TERMS
        assert REPO_ROOT in terms_path.parents
        assert ".internal" in terms_path.parts
        import subprocess

        tracked = subprocess.run(
            ["git", "ls-files", ".internal"], cwd=REPO_ROOT, capture_output=True, text=True
        ).stdout
        assert tracked.strip() == "", "the internal directory must never be tracked"
