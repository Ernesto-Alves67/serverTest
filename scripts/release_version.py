"""Seleciona a versão da release e cria sua tag somente após os builds."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

STABLE_TAG = re.compile(r"v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def next_patch_tag(tags: list[str], initial_version: str) -> str:
    versions = []
    for tag in tags:
        match = STABLE_TAG.fullmatch(tag)
        if match:
            versions.append(tuple(int(part) for part in match.groups()))
    if not versions:
        initial_tag = f"v{initial_version}"
        if not STABLE_TAG.fullmatch(initial_tag):
            raise ValueError("A versão inicial deve seguir o formato X.Y.Z.")
        return initial_tag
    major, minor, patch = max(versions)
    return f"v{major}.{minor}.{patch + 1}"


def validate_tag(tag: str) -> None:
    subprocess.run(["git", "check-ref-format", f"refs/tags/{tag}"], check=True)


def prepare_release() -> None:
    event_name = os.environ["GITHUB_EVENT_NAME"]
    requested_tag = os.environ.get("REQUESTED_TAG", "").strip()
    if event_name == "push":
        tag = os.environ["GITHUB_REF_NAME"]
    elif event_name == "workflow_dispatch":
        tag = requested_tag
    else:
        raise ValueError(f"Evento de release não suportado: {event_name}")

    if tag:
        validate_tag(tag)
        commit = git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
    else:
        project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
        tag = next_patch_tag(git("tag", "--list").splitlines(), project["project"]["version"])
        commit = git("rev-parse", "HEAD")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"tag={tag}\ncommit={commit}\n")
    print(f"Release selecionada: {tag} ({commit})")


def publish_tag(tag: str, commit: str) -> None:
    validate_tag(tag)
    resolved_commit = git("rev-parse", "--verify", f"{commit}^{{commit}}")
    ref = f"refs/tags/{tag}"
    remote_refs = git("ls-remote", "--tags", "origin", ref, f"{ref}^{{}}")
    refs = {}
    for line in remote_refs.splitlines():
        sha, name = line.split("\t", 1)
        refs[name] = sha
    existing_commit = refs.get(f"{ref}^{{}}", refs.get(ref))
    if existing_commit is not None:
        if existing_commit != resolved_commit:
            raise ValueError(f"A tag {tag} já existe e aponta para outro commit.")
        print(f"Tag existente preservada: {tag}")
        return
    # Sem force: uma tag criada externamente durante o build não será substituída.
    subprocess.run(["git", "push", "origin", f"{resolved_commit}:{ref}"], check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["prepare"]:
        prepare_release()
    elif sys.argv[1:] == ["publish-tag"]:
        publish_tag(os.environ["RELEASE_TAG"], os.environ["RELEASE_COMMIT"])
    else:
        raise SystemExit("Uso: release_version.py prepare|publish-tag")
