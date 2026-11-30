"""The candidate version is what tells two builds apart; these pin its rules."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO_DIR = Path(__file__).resolve().parents[1]
MANIFEST = REPO_DIR / "custom_components" / "companion_apk" / "manifest.json"

_spec = importlib.util.spec_from_file_location(
    "rc_version", REPO_DIR / "scripts" / "rc_version.py"
)
rc_version = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rc_version)

MINUTE = "202611301305"


def test_base_is_the_manifest_version_when_it_is_unreleased():
    # Somebody has bumped `main` to 1.2.0 but not released it: candidates are
    # candidates *for that*, and must not invent 1.2.1.
    assert (
        rc_version.candidate_version("1.2.0", ["v1.0.0", "v1.1.0"], MINUTE)
        == f"1.2.0-rc.{MINUTE}"
    )


def test_base_moves_to_the_next_patch_once_the_manifest_version_is_released():
    # The repository's actual state today: manifest 1.1.0, v1.1.0 released.
    assert (
        rc_version.candidate_version("1.1.0", ["v1.0.0", "v1.1.0"], MINUTE)
        == f"1.1.1-rc.{MINUTE}"
    )


def test_candidate_tags_do_not_push_the_base_forward():
    # The failure this guards: if `1.1.1-rc.*` counted as "1.1.1 is taken",
    # every night would claim a new patch and the base would run away from
    # the version anybody is actually working towards.
    tags = ["v1.1.0", "v1.1.1-rc.202611290000", "v1.1.1-rc.202611300000"]
    assert rc_version.candidate_version("1.1.0", tags, MINUTE) == f"1.1.1-rc.{MINUTE}"


def test_candidates_sort_above_the_stable_release_they_follow():
    # The ordering HACS relies on: a candidate is newer than the release it
    # was cut after, and older than the release it is a candidate for.
    awesomeversion = pytest.importorskip("awesomeversion")
    version = awesomeversion.AwesomeVersion

    candidate = version(rc_version.candidate_version("1.1.0", ["v1.1.0"], MINUTE))
    assert version("1.1.0") < candidate < version("1.1.1")

    earlier = version(rc_version.candidate_version("1.1.0", ["v1.1.0"], "202611290000"))
    assert earlier < candidate


def test_a_prerelease_in_the_manifest_is_refused():
    # A candidate's bump is never committed to `main`, so a manifest holding
    # one means a human needs to look, not that a version can be guessed.
    with pytest.raises(ValueError, match=re.escape("not a plain X.Y.Z")):
        rc_version.candidate_version(f"1.1.1-rc.{MINUTE}", ["v1.1.0"], MINUTE)


@pytest.mark.parametrize("minute", ["", "2026113013", "not-a-minute", "20261130130500"])
def test_a_malformed_build_minute_is_refused(minute):
    with pytest.raises(ValueError, match="build minute"):
        rc_version.candidate_version("1.1.0", ["v1.1.0"], minute)


def test_the_committed_manifest_can_actually_produce_a_candidate():
    # The gate that matters for the workflow: whatever is in the manifest
    # right now, a candidate can be cut from it without a human in the loop.
    version = json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
    assert rc_version.candidate_version(version, ["v1.0.0", "v1.1.0"], MINUTE).endswith(
        f"-rc.{MINUTE}"
    )
