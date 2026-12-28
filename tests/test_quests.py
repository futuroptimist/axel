from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest


@pytest.fixture(autouse=True)
def token_models(monkeypatch: pytest.MonkeyPatch):
    """Explicit empty model catalog; enrichment tests replace it as needed."""

    import axel.token_place as token_place

    token_place._clear_model_cache()
    models = Mock(return_value=[])
    monkeypatch.setattr(token_place, "list_models", models)
    yield models
    token_place._clear_model_cache()


def test_suggest_cross_repo_quests_links_repos(token_models: Mock) -> None:
    from axel.quests import suggest_cross_repo_quests

    repos = [
        "https://github.com/futuroptimist/axel",
        "https://github.com/futuroptimist/gabriel",
        "https://github.com/futuroptimist/token.place",
    ]

    suggestions = suggest_cross_repo_quests(repos, limit=2)

    assert len(suggestions) == 2
    first = suggestions[0]
    assert first["repos"] == ["futuroptimist/axel", "futuroptimist/gabriel"]
    assert "axel" in first["summary"].lower()
    assert "gabriel" in first["summary"].lower()
    assert "security" in first["details"].lower()
    # All pairs are enriched before ranking, even with a small result limit.
    token_models.assert_called_once_with(
        base_url="http://localhost:5000/api/v1", api_key=None
    )


def test_suggest_cross_repo_quests_mentions_gabriel_for_sensitive_pairs(
    token_models: Mock,
) -> None:
    from axel.quests import suggest_cross_repo_quests

    repos = [
        "https://github.com/futuroptimist/token.place",
        "https://github.com/futuroptimist/dspace",
    ]

    suggestions = suggest_cross_repo_quests(repos, limit=1)

    assert "gabriel" in suggestions[0]["details"].lower()
    token_models.assert_called_once()


def test_suggest_cross_repo_quests_prioritizes_token_template(
    token_models: Mock,
) -> None:
    from axel.quests import suggest_cross_repo_quests

    repos = [
        "https://github.com/futuroptimist/token.place",
        "https://github.com/futuroptimist/blog",
    ]

    suggestions = suggest_cross_repo_quests(repos, limit=1)
    details = suggestions[0]["details"].lower()

    assert "gabriel" in details
    assert "token.place" in details
    token_models.assert_called_once()


def test_suggest_cross_repo_quests_enriches_token_place_with_models(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import axel.token_place as token_place
    from axel.quests import suggest_cross_repo_quests

    monkeypatch.setattr(
        token_place,
        "list_models",
        lambda base_url=None, api_key=None, timeout=token_place.DEFAULT_TIMEOUT: [
            "llama-3-8b-instruct",
            "llama-3-8b-instruct:alignment",
        ],
    )

    repos = [
        "https://github.com/futuroptimist/token.place",
        "https://github.com/futuroptimist/dspace",
    ]

    suggestions = suggest_cross_repo_quests(repos, limit=1)
    details = suggestions[0]["details"].lower()

    assert "llama-3-8b-instruct" in details
    assert "token.place" in details


def test_suggest_cross_repo_quests_handles_token_place_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import axel.token_place as token_place
    from axel.quests import suggest_cross_repo_quests

    def boom(**_: object) -> list[str]:  # pragma: no cover - helper
        raise token_place.TokenPlaceError("offline")

    monkeypatch.setattr(token_place, "list_models", boom)

    repos = [
        "https://github.com/futuroptimist/token.place",
        "https://github.com/futuroptimist/axel",
    ]

    suggestions = suggest_cross_repo_quests(repos, limit=1)
    details = suggestions[0]["details"].lower()

    assert "token.place" in details
    assert "llama-3-8b" not in details


def test_suggest_cross_repo_quests_forwards_token_place_config(
    monkeypatch: pytest.MonkeyPatch,
    token_models: Mock,
) -> None:
    import axel.quests as quests

    captured: dict[str, tuple[str | None, str | None]] = {}

    def fake_detail(
        primary_slug: str,
        secondary_slug: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> str:
        captured["slugs"] = (primary_slug, secondary_slug)
        captured["config"] = (base_url, api_key)
        return "token quest"

    monkeypatch.setattr(quests.token_place_integration, "quest_detail", fake_detail)

    repos = [
        "https://github.com/futuroptimist/token.place",
        "https://github.com/futuroptimist/dspace",
    ]

    suggestions = quests.suggest_cross_repo_quests(
        repos,
        limit=1,
        token_place_base_url="https://token.place/api/v1",
        token_place_api_key="secret",
    )

    assert captured["slugs"] == (
        "futuroptimist/token.place",
        "futuroptimist/dspace",
    )
    assert captured["config"] == ("https://token.place/api/v1", "secret")
    assert suggestions[0]["details"] == "token quest"
    token_models.assert_called_once_with(
        base_url="https://token.place/api/v1", api_key="secret"
    )


def test_suggest_cross_repo_quests_includes_featured_model_in_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import axel.token_place as token_place
    from axel.quests import suggest_cross_repo_quests

    monkeypatch.setattr(
        token_place,
        "list_models",
        lambda base_url=None, api_key=None, timeout=token_place.DEFAULT_TIMEOUT: [
            "llama-3-8b-instruct",
            "llama-3-8b-instruct:alignment",
        ],
    )

    repos = [
        "https://github.com/futuroptimist/token.place",
        "https://github.com/futuroptimist/dspace",
    ]

    suggestions = suggest_cross_repo_quests(repos, limit=1)
    summary = suggestions[0]["summary"].lower()

    assert "token.place" in summary
    assert "via llama-3-8b-instruct:alignment" in summary


@pytest.mark.parametrize(
    "repos",
    [
        [],
        ["https://github.com/futuroptimist/axel"],
    ],
)
def test_suggest_cross_repo_quests_requires_multiple_repos(repos: list[str]) -> None:
    from axel.quests import suggest_cross_repo_quests

    assert suggest_cross_repo_quests(repos) == []


def _run_quest_cli(repo_file: Path, *args: str, expected_calls: int):
    """Exercise the module entrypoint in a fresh, credential-free process.

    Parent pytest fixtures do not propagate into child interpreters. Explicitly
    inject a synthetic model catalog before running the actual __main__ code,
    and fail any unexpected Requests transport call inside the child as well.
    """
    child = """
import runpy
import sys
from unittest.mock import patch

expected_calls = int(sys.argv.pop(1))
with (
    patch(
        "requests.sessions.Session.request",
        side_effect=AssertionError("Unexpected HTTP"),
    ),
    patch("axel.token_place.list_models", return_value=[]) as models,
):
    runpy.run_module("axel.quests", run_name="__main__", alter_sys=True)
    assert models.call_count == expected_calls
"""
    return subprocess.run(
        [
            sys.executable,
            "-c",
            child,
            str(expected_calls),
            "--path",
            str(repo_file),
            *args,
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(Path(__file__).resolve().parents[1])},
        check=True,
    )


def test_cli_prints_suggestions(tmp_path: Path) -> None:
    repo_file = tmp_path / "repos.txt"
    repo_file.write_text(
        "https://github.com/futuroptimist/axel\n"
        "https://github.com/futuroptimist/gabriel\n"
        "https://github.com/futuroptimist/token.place\n"
    )

    result = _run_quest_cli(repo_file, "--limit", "1", expected_calls=1)

    output = result.stdout.lower()
    assert "axel" in output
    assert "gabriel" in output
    assert "quest" in output


def test_cli_forwards_token_place_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, token_models: Mock
) -> None:
    import axel.quests as quests

    repo_file = tmp_path / "repos.txt"
    repo_file.write_text(
        "https://github.com/futuroptimist/token.place\n"
        "https://github.com/futuroptimist/axel\n",
        encoding="utf-8",
    )

    captured: list[tuple[str | None, str | None]] = []

    def fake_detail(
        primary_slug: str,
        secondary_slug: str,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> str:
        captured.append((base_url, api_key))
        return "configured quest"

    monkeypatch.setattr(quests.token_place_integration, "quest_detail", fake_detail)

    quests.main(
        [
            "--path",
            str(repo_file),
            "--limit",
            "1",
            "--token-place-url",
            "https://token.place/api/v1",
            "--token-place-key",
            "secret",
        ]
    )

    assert captured == [("https://token.place/api/v1", "secret")]
    token_models.assert_called_once_with(
        base_url="https://token.place/api/v1", api_key="secret"
    )


def test_suggest_cross_repo_quests_handles_incomplete_urls() -> None:
    from axel.quests import suggest_cross_repo_quests

    repos = [
        "https://github.com/futuroptimist/axel",
        "https://example.com/solo",
        "https://example.com",
    ]

    suggestions = suggest_cross_repo_quests(repos, limit=3)
    slugs = [tuple(item["repos"]) for item in suggestions]

    assert ("futuroptimist/axel", "solo") in slugs
    assert ("example.com", "futuroptimist/axel") in slugs
    assert any("share context" in item["details"] for item in suggestions)


def test_suggest_cross_repo_quests_formats_default_detail() -> None:
    from axel.quests import suggest_cross_repo_quests

    repos = [
        "https://github.com/example/alpha",
        "https://github.com/example/beta",
    ]

    suggestions = suggest_cross_repo_quests(repos, limit=1)

    assert suggestions[0]["details"] == (
        "Plan a quest where example/alpha and example/beta share context to "
        "unlock a cross-repo improvement."
    )


def test_suggest_cross_repo_quests_respects_limit_zero() -> None:
    from axel.quests import suggest_cross_repo_quests

    repos = [
        "https://github.com/futuroptimist/axel",
        "https://github.com/futuroptimist/gitshelves",
    ]

    assert suggest_cross_repo_quests(repos, limit=0) == []


def test_suggest_cross_repo_quests_deduplicates_case_insensitive() -> None:
    from axel.quests import suggest_cross_repo_quests

    repos = [
        "https://github.com/futuroptimist/Axel",
        "https://github.com/futuroptimist/axel",
        "https://github.com/futuroptimist/gitshelves",
    ]

    suggestions = suggest_cross_repo_quests(repos)

    assert len(suggestions) == 1
    assert suggestions[0]["repos"] == ["futuroptimist/Axel", "futuroptimist/gitshelves"]


def test_cli_handles_no_suggestions(tmp_path: Path) -> None:
    repo_file = tmp_path / "repos.txt"
    repo_file.write_text("https://github.com/futuroptimist/axel\n")

    result = _run_quest_cli(repo_file, expected_calls=0)

    assert "no quests available" in result.stdout.lower()


def test_main_prints_quests(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo_file = tmp_path / "repos.txt"
    repo_file.write_text(
        "https://github.com/futuroptimist/axel\n"
        "https://github.com/futuroptimist/gabriel\n"
    )

    from axel.quests import main

    main(["--path", str(repo_file), "--limit", "1"])

    output = capsys.readouterr().out.lower()
    assert "axel" in output
    assert "gabriel" in output
    assert "quest" in output


def test_main_handles_no_suggestions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo_file = tmp_path / "repos.txt"
    repo_file.write_text("https://github.com/futuroptimist/axel\n")

    from axel.quests import main

    main(["--path", str(repo_file)])

    output = capsys.readouterr().out.lower()
    assert "no quests available" in output


def test_unmocked_model_transport_is_rejected() -> None:
    """Regressions fail closed, rather than consult a live model service."""
    import requests

    with pytest.raises(AssertionError, match="Unit tests must mock HTTP requests"):
        requests.get("https://example.invalid/models", timeout=1)
