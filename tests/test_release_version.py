import runpy
from pathlib import Path

import pytest


@pytest.fixture
def release_script() -> dict:
    script = Path(__file__).resolve().parents[1] / "scripts" / "release_version.py"
    return runpy.run_path(str(script))


@pytest.mark.parametrize(("tags", "expected"), [
    (["v1.1.1"], "v1.1.2"),
    (["v1.1.9", "v1.1.2"], "v1.1.10"),
    (["v1.9.99", "v1.10.0", "v1.2.999"], "v1.10.1"),
    (["v2.0.0-rc.1", "v1.1.1", "backup", "v01.2.3"], "v1.1.2"),
    ([], "v0.1.0"),
])
def test_patch_increment_uses_highest_stable_numeric_version(
    release_script: dict, tags: list[str], expected: str,
) -> None:
    assert release_script["next_patch_tag"](tags, "0.1.0") == expected


def test_automatic_release_keeps_exact_build_commit(
    release_script: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "0.1.0"\n')
    output = tmp_path / "outputs"
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("REQUESTED_TAG", "")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    prepare = release_script["prepare_release"]
    monkeypatch.setitem(prepare.__globals__, "git", lambda *args: (
        "v1.1.9\nv1.1.2" if args == ("tag", "--list") else "a" * 40
    ))

    prepare()

    assert output.read_text() == f'tag=v1.1.10\ncommit={"a" * 40}\n'


@pytest.mark.parametrize("event_name", ["push", "workflow_dispatch"])
def test_existing_tag_resolves_its_commit_without_incrementing(
    release_script: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    event_name: str,
) -> None:
    output = tmp_path / "outputs"
    monkeypatch.setenv("GITHUB_EVENT_NAME", event_name)
    monkeypatch.setenv("GITHUB_REF_NAME", "v1.2.3")
    monkeypatch.setenv("REQUESTED_TAG", "v1.2.3")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    prepare = release_script["prepare_release"]
    calls = []

    def fake_git(*args: str) -> str:
        calls.append(args)
        return "b" * 40

    monkeypatch.setitem(prepare.__globals__, "git", fake_git)
    prepare()

    assert calls == [("rev-parse", "--verify", "refs/tags/v1.2.3^{commit}")]
    assert output.read_text() == f'tag=v1.2.3\ncommit={"b" * 40}\n'


@pytest.mark.parametrize("annotated", [False, True])
def test_publishing_preserves_an_existing_matching_tag(
    release_script: dict, monkeypatch: pytest.MonkeyPatch, annotated: bool,
) -> None:
    publish = release_script["publish_tag"]
    commit = "c" * 40
    remote = f"{commit}\trefs/tags/v1.2.3"
    if annotated:
        remote = f'{"d" * 40}\trefs/tags/v1.2.3\n{commit}\trefs/tags/v1.2.3^{{}}'
    monkeypatch.setitem(publish.__globals__, "git", lambda *args: (
        remote if args[0] == "ls-remote" else commit
    ))

    publish("v1.2.3", commit)


def test_publishing_refuses_a_tag_pointing_to_another_commit(
    release_script: dict, monkeypatch: pytest.MonkeyPatch,
) -> None:
    publish = release_script["publish_tag"]
    monkeypatch.setitem(publish.__globals__, "git", lambda *args: (
        f'{"d" * 40}\trefs/tags/v1.2.3' if args[0] == "ls-remote" else "c" * 40
    ))
    with pytest.raises(ValueError, match="outro commit"):
        publish("v1.2.3", "c" * 40)


def test_publishing_pushes_only_the_selected_commit_without_force(
    release_script: dict, monkeypatch: pytest.MonkeyPatch,
) -> None:
    publish = release_script["publish_tag"]
    commit = "e" * 40
    monkeypatch.setitem(publish.__globals__, "git", lambda *args: (
        "" if args[0] == "ls-remote" else commit
    ))
    calls = []
    monkeypatch.setattr(
        publish.__globals__["subprocess"], "run",
        lambda command, **kwargs: calls.append(command),
    )

    publish("v1.2.3", commit)

    assert calls[-1] == ["git", "push", "origin", f"{commit}:refs/tags/v1.2.3"]

