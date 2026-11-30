"""Guards on the publisher, because this repository is public.

A release asset here is world-readable permanently and deleting the release does
not unpublish it, so the "nothing of the house" scan is the gate that cannot be
allowed to rot. Its patterns are shell, which nothing else would ever exercise;
these tests run them against the addresses they exist to catch and against the
version strings they must not trip over.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
PUBLISHER = WORKFLOWS / "release-candidate.yml"


def _workflow(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _publisher_steps() -> list[dict]:
    return _workflow(PUBLISHER)["jobs"]["publish"]["steps"]


def _step(needle: str) -> dict:
    for step in _publisher_steps():
        if needle in step.get("name", ""):
            return step
    raise AssertionError(f"no publish step named like {needle!r}")


def _scan_patterns() -> list[str]:
    run = _step("Nothing of the house")["run"]
    patterns = re.findall(r"scan '([^']+)'", run)
    assert patterns, "the 'nothing of the house' step has no scan patterns left"
    return patterns


@pytest.fixture(scope="module")
def address_pattern() -> re.Pattern:
    """Return the pattern that must catch a controller address in an asset."""
    for pattern in _scan_patterns():
        if "192" in pattern:
            return re.compile(pattern)
    raise AssertionError("no private-network-address pattern in the publisher")


@pytest.mark.parametrize(
    "line",
    [
        # The controller that drives the occupied house, and the instance the
        # sibling card product talks to. These two are the point.
        'CONTROLLER = "192.168.0.68"',
        "base_url: http://192.168.0.118:8123",
        'ip = "10.0.0.1"',
        "host=172.16.4.9",
        "  - 192.168.1.10",
    ],
)
def test_a_controller_address_is_caught(address_pattern, line):
    assert address_pattern.search(line), f"would have been published: {line}"


@pytest.mark.parametrize(
    "line",
    [
        # This product is full of version strings, and a gate that cries wolf
        # on them is a gate somebody switches off.
        'version = "10.2.3"',
        '"version": "1.1.1-rc.202611301400"',
        '"homeassistant": "2025.2.0"',
        "pytest-homeassistant-custom-component==0.13.316",
        "versionCode 2026110",
    ],
)
def test_version_strings_are_not_mistaken_for_addresses(address_pattern, line):
    assert not address_pattern.search(line), f"false positive on: {line}"


def test_house_data_and_credentials_are_scanned_for():
    patterns = " ".join(_scan_patterns())
    # Not an exhaustive list -- just the ones whose removal would be silent.
    assert "ha_binding" in patterns
    assert "PRIVATE KEY" in patterns


def test_the_component_as_committed_passes_the_scan():
    # If this ever fails, a candidate cannot be published -- which is the
    # intended behaviour, and this says so here rather than in a 3am cron.
    component = Path(__file__).resolve().parents[1] / "custom_components"
    patterns = [re.compile(p) for p in _scan_patterns()]
    for path in sorted(component.rglob("*")):
        if not path.is_file() or path.suffix == ".png":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), start=1):
            for pattern in patterns:
                assert not pattern.search(line), f"{path}:{number}: {line!r}"


def test_the_publisher_never_writes_to_main():
    # `main` keeps the plain version a human set. The candidate's manifest bump
    # is committed and only its TAG is pushed, so the commit hangs off the tag
    # and is on no branch. A push of anything but a tag ref here would put an
    # automated nightly commit on the owner's main.
    pushes = [
        line.strip()
        for step in _publisher_steps()
        for line in str(step.get("run", "")).splitlines()
        if re.search(r"\bgit push\b", line)
    ]
    assert pushes, "the publisher pushes nothing, so no candidate would be tagged"
    for push in pushes:
        assert "refs/tags/" in push, f"pushes something other than a tag: {push}"
        assert ":main" not in push and " main" not in push, f"touches main: {push}"


def test_the_gates_are_the_validate_workflow_itself():
    # Restating validate.yml's jobs here would let the publisher's gate set
    # drift from the one pull requests are held to.
    jobs = _workflow(PUBLISHER)["jobs"]
    assert jobs["gates"]["uses"] == "./.github/workflows/validate.yml"
    assert jobs["publish"]["needs"] == ["decide", "gates"]
    # And validate.yml has to stay callable, or the publisher cannot run.
    triggers = _workflow(WORKFLOWS / "validate.yml")
    assert "workflow_call" in (triggers.get("on") or triggers[True])


def test_publishing_is_the_only_job_that_can_write():
    jobs = _workflow(PUBLISHER)["jobs"]
    assert jobs["publish"]["permissions"]["contents"] == "write"
    assert _workflow(PUBLISHER)["permissions"]["contents"] == "read"


def test_candidates_are_only_cut_from_main():
    # `workflow_dispatch` can be fired from any branch. This repository is
    # public, so without this guard a candidate built from an unmerged branch
    # would become a world-readable release -- which is how a sibling product
    # published one off an open PR.
    decide = _workflow(PUBLISHER)["jobs"]["decide"]["steps"]
    run = "".join(str(step.get("run", "")) for step in decide)
    assert "refs/heads/main" in run
    assert "github.ref" in str(decide)


def test_candidates_are_always_prereleases():
    # The prerelease flag is what keeps a candidate out of HACS for anybody
    # who has not opted in, and what keeps it from becoming `latest`.
    run = _step("Publish the prerelease")["run"]
    assert "--prerelease" in run
