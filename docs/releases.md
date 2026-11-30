# Releases and the candidate channel

Two channels, and the difference between them is whether a person has installed
the build and looked at it.

| | stable | candidate |
|---|---|---|
| version | `1.1.0` | `1.1.1-rc.202611301400` |
| GitHub release | normal | **prerelease** |
| who is offered it | everybody | only controllers that opted in |
| cut by | a person, deliberately | `release-candidate.yml`, nightly |
| has it run on a controller? | yes, that is what promoted it | **not necessarily** |

A candidate is any commit on `main` that passed every gate the product has,
packaged into the thing you install. It is **not** a promotion and not a claim
that the next release will carry that number — it exists so a build can be put
on a controller other than the one it was written on, which is the only way
some problems ever show up.

## Installing a candidate on a test controller

**Through HACS** — the normal route, and it is a per-repository opt-in:

1. HACS → **Companion App APK Mirror** → the ⋮ menu → **Redownload**.
2. Enable **Show beta versions**.
3. Pick the candidate from the version list.
4. Restart Home Assistant.

Because that toggle is set per repository on one controller, controllers you
have not touched stay on stable and are *never offered a candidate*. That is
the whole mechanism — there is no second repository and no separate install
source.

**Without HACS**, each candidate carries a zip laid out as the configuration
directory, so there is no renaming step:

```sh
echo '<digest from the release notes>  companion_apk-<version>.zip' | sha256sum -c -
unzip -o companion_apk-<version>.zip -d /homeassistant
```

Then restart Home Assistant. To go back, install the newest non-prerelease
version the same way.

## How the nightly publisher works

`.github/workflows/release-candidate.yml`, at 03:23 UTC, plus
`workflow_dispatch` with a `force` input when you want one now.

**It publishes only when something has landed.** Each candidate's tag sits on a
commit whose *parent* is the `main` commit it was cut from, so "has anything
landed since the last candidate?" is answered by comparing `main`'s tip to that
parent. There is no state file to drift, and a quiet night costs one checkout
and stops. This is why the repository can be quiet for a week and produce
nothing — that is the design, not a broken schedule.

**The gates run on the tree being shipped.** The publisher *calls*
`validate.yml` rather than restating its jobs, so the gate set has one
definition and the candidate is held to exactly what a pull request is held to.
Add a gate to `validate.yml` and candidates require it automatically. Nothing is
inferred from whether some earlier run went green.

**`main` is never written to.** The candidate's version has to be in
`manifest.json` — HACS installs an integration from the tag's source tree, and a
build that reports `1.1.0` while being a different tree is unanswerable when you
are standing at a controller wondering what is on it. So the publisher commits
the bump and pushes **only the tag**. The commit hangs off the tag and is on no
branch; `main` keeps the plain version a human set.

**Versions are never reused.** `X.Y.Z-rc.<12-digit UTC minute>`. The base `X.Y.Z`
is the manifest's version when no release has claimed it yet, otherwise the next
patch — the smallest number that sorts above the current stable and below the
release it is a candidate for, which is the ordering HACS relies on. See
`scripts/rc_version.py`; the rules are pinned in `tests/test_rc_version.py`.

**Old candidates are pruned to the newest ten, and their tags are kept.** A tag
is 20 bytes, it is what the change detection reads, and it means a pruned
candidate can still be rebuilt from the exact tree. An old tag with no release
is housekeeping, not a fault.

## 🔴 This repository is public

A release asset here is world-readable permanently, and deleting the release
does not unpublish what has already been fetched. So a candidate may contain
the product and **nothing of the house**: no `ha_binding.json`, no real entity
ids, no controller addresses, no state pulls, no tokens.

That is enforced, not trusted. Before publishing, the publisher asserts the
archive holds *exactly* the git-tracked files under
`custom_components/companion_apk` — an allowlist, so a file added anywhere else
in the repository cannot ride along whatever it contains — that those files are
byte-identical to what the gates ran against apart from the version field, and
then scans the bytes for private network addresses, house data filenames,
access tokens and private keys.

The private sibling products never needed that check, which is exactly how
copying one of their workflows into this repository would lose it. If you edit
the packaging step, the check stays.

`homeassistant.local` is deliberately not treated as a marker: it is the
documented default hostname and says nothing about anyone's house.

## Promoting a candidate to a release

Deliberate, and still a human step. A candidate that has run on a test
controller without trouble gets cut as a normal release on the same tree: bump
`manifest.json` on `main` to the plain `X.Y.Z`, tag it, publish a release that
is **not** flagged prerelease. Candidates then start coming out as
`X.Y.(Z+1)-rc.*` on their own, with nothing to reconfigure.

A build that never reached a controller is not released.

## Nothing here installs anything

The publisher packages and publishes. It does not reach a Home Assistant
instance, and nothing in it should be made to: installing is a change to a
house somebody lives in, and it stays the owner's call, per controller.
