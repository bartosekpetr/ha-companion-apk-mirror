"""Work out the version string for the next release candidate.

A candidate is identified by the UTC minute it was built, carried in the
semver prerelease field: ``1.1.1-rc.202611301305``. That shape is deliberate.

* It is **parseable semver**, which HACS requires -- HACS compares versions
  with AwesomeVersion, so a tag like ``rc-202611301305`` (which is what the
  sibling Lovelace product uses, having no installer format to satisfy) would
  not sort against ``1.1.0`` at all.
* It sorts **above** the current stable and **below** the release it is a
  candidate for, so a controller on the candidate channel is always offered
  the newest candidate and never offered one as an upgrade from a real
  release.
* The minute makes it **unique per tree**, with no counter to keep somewhere.
  Reusing a version number for a different tree is the one thing the release
  policy forbids outright, because it is what makes "which build is on this
  controller?" unanswerable.

The base ``X.Y.Z`` is not a promise about what the next release will be
numbered. It is the smallest version that sorts correctly, which is:

* the manifest's own version, when no stable release has claimed it yet --
  so once somebody bumps ``main`` to ``1.2.0``, candidates immediately become
  ``1.2.0-rc.*`` without this script needing to be told;
* otherwise the next patch, because the manifest still carries the version
  that is already released and a candidate has to sort above it.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

#: A plain release version. The manifest on `main` must carry one of these:
#: a manifest that already holds a prerelease means a previous candidate's
#: bump was committed to `main` by mistake, and guessing which release it was
#: heading for would be inventing a version number.
RELEASE_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

#: The 12-digit UTC build minute, YYYYMMDDHHMM.
BUILD_MINUTE = re.compile(r"^\d{12}$")


def next_patch(version: str) -> str:
    """Return ``version`` with its patch component incremented."""
    major, minor, patch = (int(part) for part in version.split("."))
    return f"{major}.{minor}.{patch + 1}"


def candidate_version(manifest_version: str, tags: list[str], minute: str) -> str:
    """Return the ``X.Y.Z-rc.<minute>`` version for this build."""
    if not BUILD_MINUTE.match(minute):
        raise ValueError(f"{minute!r} is not a 12-digit UTC build minute")
    if not RELEASE_VERSION.match(manifest_version):
        raise ValueError(
            f"the manifest version {manifest_version!r} is not a plain X.Y.Z. "
            "A candidate's version bump is never committed to `main`, so this "
            "means the manifest needs fixing by hand before a candidate can "
            "be cut."
        )

    # Only plain `vX.Y.Z` tags count as "already released". Candidate tags
    # must not push the base forward, or every candidate would claim a new
    # patch version and the base would run away from reality.
    released = {tag[1:] for tag in tags if RELEASE_VERSION.match(tag.removeprefix("v"))}
    base = manifest_version
    if base in released:
        base = next_patch(base)
    return f"{base}-rc.{minute}"


def main(argv: list[str] | None = None) -> int:
    """Print the next candidate version, for the publishing workflow to tag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=pathlib.Path)
    parser.add_argument(
        "--minute", required=True, help="the 12-digit UTC build minute, YYYYMMDDHHMM"
    )
    parser.add_argument(
        "--tags",
        type=pathlib.Path,
        help="file holding one existing tag per line; stdin when omitted",
    )
    args = parser.parse_args(argv)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    raw = args.tags.read_text(encoding="utf-8") if args.tags else sys.stdin.read()
    tags = [line.strip() for line in raw.splitlines() if line.strip()]

    print(candidate_version(manifest["version"], tags, args.minute))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
