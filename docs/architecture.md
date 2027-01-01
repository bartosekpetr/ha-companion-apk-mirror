# Architecture — the mirror pipeline and where provenance actually lives

What this project is made of, where an artifact's identity is established, where
it could be substituted, and which way data moves across every edge.

*Diagram current as of `a64adaa` — 2026-12-04.* Kept up to date by the
"Architecture diagram upkeep — ha companion apk mirror" routine, which re-checks
this file against the commits made since that baseline whenever work happens in
the project. Checked `20c93a6..a64adaa` on 2026-12-04. That range **did** change
the system: it added a nightly publisher that packages this repository's own
source and puts it on GitHub as a world-readable prerelease, which turns the CI
workflow from an advisory signal into a gate on a real artifact path. §0, §1, §2,
§5, §6, §7 and §8 are revised and §0a and §3b are new. §3 and §4 are the mirror
and are byte-unchanged — `custom_components/` is identical at `f4e1409` and
`a64adaa`, so every claim they make still describes exactly the tree it names.

Derived from the code, config, CI workflows, tests and docs in this repository at
`a64adaa`, and from the one release candidate this repository has actually
published. **What was reached this time, which is a change from earlier
revisions:** read-only calls to `api.github.com` for this repository's own
pull-request and release lists, and one download of the public release asset
`companion_apk-1.1.1-rc.202611301345.zip` (62 748 bytes) in order to check its
bytes against its own published digest. Nothing was written anywhere. **No live
system was touched:** no Home Assistant instance, no KNX controller, no Android
device, and no upstream APK was fetched. §8 is the honest confidence table and it
names what was never probed rather than drawing it as if it had been.

---

## 0. The correction that reframes everything below

There are **two pipelines in this repository, and they do not touch each
other**:

| | **Pipeline A — the artifact mirror** | **Pipeline B — the integration's own code** |
|---|---|---|
| what moves | the companion app APK | this repo's Python source |
| where it runs | **inside the user's house, at Home Assistant runtime** | GitHub → HACS → the user's config dir |
| who triggers it | a timer in `coordinator.py`, or a service call | a human for a stable release; **a 03:23 UTC cron for a candidate** |
| CI involvement | **none** | `validate.yml` gates **nothing** on the stable path and **is the gate** on the candidate path |
| where identity is established | upstream, at signing — not here | nowhere cryptographic; a digest is self-attested in the same run that made the bytes |

**No GitHub Actions workflow in this repository fetches, mirrors, re-publishes
or releases an APK.** That sentence is still true at `a64adaa`, and it is now the
one most likely to be misread, because there *is* a publishing workflow —
`.github/workflows/release-candidate.yml` — and what it publishes is this
repository's own Python source packaged as a zip, never the APK. The
fetch-and-republish of the APK still happens at runtime, on the user's own Home
Assistant host, under that host's network identity and filesystem permissions.

That matters for provenance because it moves the entire trust boundary off
GitHub's infrastructure and onto the Home Assistant host. There is no CI
identity, no signing step and no attestation anywhere in Pipeline A. §3 and §4
are about Pipeline A; §3b is Pipeline B's new publication path and §5 is the
permission boundary of both workflows.

---

## 0a. The CI workflow is advisory on one path and load-bearing on another

The same file, `.github/workflows/validate.yml`, now has two completely
different jobs in this system depending on who started it. The previous revision
of this document said it "gates nothing". That is still true of the path most
people look at, and false of the one that publishes an artifact.

| | triggered by `push` / `pull_request` / the Monday cron | called by `release-candidate.yml` as its `gates` job |
|---|---|---|
| what consumes the verdict | **nothing.** HACS reads tags and releases directly; a red build does not block an install | **the `publish` job.** `needs: [decide, gates]`, so a red gate means no candidate exists |
| what a failure costs | a red tick somebody may or may not look at | the night's candidate is not published |
| if the file were deleted | nothing changes for the product | **the publisher cannot run at all** — `uses: ./.github/workflows/validate.yml` fails to resolve |

Two consequences that are easy to get wrong:

- **`main` is no longer the complete record of what is installed somewhere.** A
  candidate's version bump is committed and only its *tag* is pushed, so the
  tree a beta-channel controller installs hangs off a tag and is **on no
  branch**. `git log main` will never show it. Verified on the one candidate
  that exists: `fd1859b` is contained by no branch, and its parent is `a64adaa`,
  `main`'s tip. §3b.
- **The hardening is on the publisher, not on the gate.** Every action in
  `release-candidate.yml` is pinned to a commit SHA and its token is scoped per
  job. Every action in `validate.yml` is on a mutable ref (`@master`, `@main`,
  `@v7`) and it carries no `permissions:` block at all. So the code that decides
  whether a world-readable release gets published is the *unpinned* half. §5.

---

## 1. The whole system

```
 ══════════════ GitHub — off-premises, not operated by this project ══════════════

  home-assistant/android                 bartosekpetr/ha-companion-apk-mirror
  ┌────────────────────────────┐         ┌────────────────────────────────────┐
  │ builds and SIGNS the APK   │         │ THIS REPO — integration source     │
  │ with the HA project key    │         │ custom_components/companion_apk/   │
  │   │ publishes a release    │         │ main · tags v1.0.0, v1.1.0, rc.*   │
  │   ▼                        │         └──┬──────────────────────┬──────────┘
  │ app-<flavor>-release.apk   │            │ push · PR · dispatch │ tag +
  │ version_code.txt           │            ▼ Mon 04:00 · 03:23 UTC│ release
  └────┬──────────────────┬────┘      ┌──────────────────────┐     │ (manual)
       │ metadata         │ bytes     │ Actions              │     │
       ▼                  ▼           │ validate.yml         │     ▼
 ┌──────────────┐ ┌──────────────────┐│  hassfest·HACS·tests │ ┌────────────┐
 │ api.github   │ │ release-assets.  ││  ruff · MUTABLE refs │ │ HACS       │ ◀ 2 channels
 │   .com       │ │ githubusercontent││ release-candidate.yml├▶│ custom     │   in; see the
 │ /repos/home- │ │   .com           ││  CALLS validate.yml  │ │ repository │   legend below
 │ assistant/   │ │ (302 target of   │└──────────────────────┘ └─────┬──────┘
 │ android/     │ │ browser_download │                               │
 │ releases     │ │ _url)            │                               │
 └──────┬───────┘ └────────┬─────────┘                               │
        │ HTTPS            │ HTTPS, NO Authorization header          │ installs
        │ token if         │ ON PURPOSE (redirects off-host)         │ source
        │ configured       │                                         │ into
 ═══════╪══════════════════╪═════════════════════════════════════════╪════════
        │   on premises: the Home Assistant host and its LAN         │
        ▼                  ▼                                         ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ Home Assistant                    config/custom_components/companion_apk │
 │                                                                          │
 │  config_flow ──writes──▶ ConfigEntry  (data + options, single instance)  │
 │                               │ re-read on every access                  │
 │                               ▼                                          │
 │  ┌────────────────────────────────────────────────┐                      │
 │  │ CompanionApkCoordinator                        │                      │
 │  │ polls every N h (default 6, allowed 1–168)     │                      │
 │  │ _releases_cache = last 30 release payloads     │                      │
 │  └──┬──────────────────────────────┬──────────────┘                      │
 │     │ pure decision                │ spawns a background download task,  │
 │     ▼                              ▼ only when auto_download is on       │
 │  ┌───────────────┐   ┌──────────────────────────────────────┐            │
 │  │ github.py     │   │ ApkStore                             │            │
 │  │ no I/O,       │   │ <config>/companion_apk/              │            │
 │  │ no HA import  │   │   home-assistant-companion-*.apk     │            │
 │  │ parse/select/ │   │   index.json                         │            │
 │  │ sort releases │   │ stream ▸ .part ▸ byte-count check ▸  │            │
 │  └───────────────┘   │ os.replace ▸ record SHA-256          │            │
 │                      └──┬───────────────────────────────┬───┘            │
 │                         │ read                          │ read           │
 │  ┌──────────────────────┴───┐   ┌───────────────────────┴──────────────┐ │
 │  │ entities (entity.py)     │   │ http_views — 4 views, all registered │ │
 │  │  update.companion_…      │   │ with requires_auth = False ALWAYS;   │ │
 │  │  sensor.…latest_release  │   │ the auth option is enforced INSIDE   │ │
 │  │  sensor.…mirrored_version│   │ each handler                         │ │
 │  │  install ────────────────┼─┐ │  /api/companion_apk/         (HTML)  │ │
 │  └──────────────────────────┘ │ │  /api/companion_apk/latest.apk       │ │
 │  ┌──────────────────────────┐ │ │  /api/companion_apk/apk/{version}    │ │
 │  │ services: download /     ├─┤ │  /api/companion_apk/manifest.json    │ │
 │  │ refresh / purge          │ │ └───────────────────┬──────────────────┘ │
 │  └──────────────────────────┘ │                     │                    │
 │                               └──▶ ApkStore.async_download               │
 └───────────────────────────────────────────────────┬──────────────────────┘
                                                     │ plain HTTP and
                                                     │ unauthenticated
                                                     │ by default
                                                     ▼
                                   ┌─────────────────────────────────────┐
                                   │ tablet browser / download manager   │
                                   │                 │                   │
                                   │                 ▼                   │
                                   │ Android package installer           │
                                   │ VERIFIES THE APK SIGNATURE  ◀────── the only
                                   └─────────────────────────────────────┘ cryptographic
                                                                          identity check
                                                                          in the chain

  the two channels into HACS, both carrying this repo's source (§3b):
    stable    ── a human bumps main, tags it, publishes a NON-prerelease
    candidate ── release-candidate.yml publishes a PRERELEASE + zip asset to
                 GitHub Releases, from a commit that is on no branch; a
                 controller is offered it only with "Show beta versions" on

  build-time only, not on any data path:
    brand/icon.svg ──▶ scripts/render_brand_icon.py ──▶ custom_components/.../brand/*.png
    brand/icon.svg ──▶ (hand-inlined copy) ──────────▶ http_views.ICON_SVG
                       tests/test_brand_icon.py asserts the two stay in step
```

Same graph in Mermaid, with every direction made explicit:

```mermaid
graph TB
    subgraph gh["GitHub - off-premises"]
        UP["home-assistant/android<br/>builds and SIGNS the APK"]
        API["api.github.com<br/>/repos/home-assistant/android/releases"]
        CDN["release-assets.githubusercontent.com<br/>302 target of browser_download_url"]
        REPO["bartosekpetr/ha-companion-apk-mirror<br/>integration source - main, tags v1.0.0, v1.1.0, rc.*"]
        CI["Actions validate.yml<br/>hassfest, HACS, pytest, ruff<br/>mutable action refs, no permissions block"]
        RC["Actions release-candidate.yml<br/>decide, gates, package, scan, tag, publish<br/>SHA-pinned, contents write in publish only"]
        REL["GitHub Releases<br/>prerelease v1.1.1-rc.&lt;minute&gt; plus zip asset<br/>tagged commit is on NO branch"]
    end

    HACS["HACS<br/>custom repository"]

    subgraph host["Home Assistant host - on premises"]
        CFG["config_flow<br/>ConfigEntry data plus options"]
        COORD["CompanionApkCoordinator<br/>polls every N hours"]
        SEL["github.py<br/>pure selection, no I/O"]
        STORE["ApkStore<br/>config/companion_apk/<br/>apk files plus index.json"]
        ENT["update entity plus 2 sensors"]
        SVC["services download, refresh, purge"]
        VIEWS["http_views<br/>4 public endpoints"]
    end

    subgraph lan["LAN"]
        TAB["tablet browser<br/>download manager"]
        PM["Android package installer<br/>verifies the APK signature"]
    end

    UP -->|"publishes release metadata"| API
    UP -->|"uploads asset bytes"| CDN
    REPO -->|"push, PR, Mon 04:00 cron, dispatch"| CI
    REPO -->|"03:23 UTC cron, or dispatch from main only"| RC
    RC -->|"calls validate.yml as its gates job"| CI
    CI -->|"pass or fail - the ONLY consumer of this verdict"| RC
    RC -->|"bump committed, TAG ONLY pushed, zip uploaded"| REL
    REPO -->|"manual tag plus GitHub release - stable channel"| HACS
    REL -->|"candidate channel, per-controller beta opt-in"| HACS
    HACS -->|"installs source into config/custom_components/"| CFG
    CFG -->|"flavor, interval, token, auth, retention"| COORD
    COORD -->|"GET releases per_page=30<br/>token only here"| API
    API -->|"release JSON, newest 30"| COORD
    COORD -->|"release payloads"| SEL
    SEL -->|"ReleaseInfo or None"| COORD
    COORD -->|"background task, only if auto_download"| STORE
    SVC -->|"download, purge"| STORE
    ENT -->|"async_install"| STORE
    STORE -->|"GET asset, NO Authorization header"| CDN
    CDN -->|"APK bytes"| STORE
    STORE -->|"MirroredApk index entries"| ENT
    STORE -->|"file path plus recorded metadata"| VIEWS
    COORD -->|"CompanionApkData snapshot"| ENT
    COORD -->|"upstream and mirrored state"| VIEWS
    VIEWS -->|"HTTP, unauthenticated by default"| TAB
    TAB -->|"user opens the downloaded file"| PM
    CI -.->|"on push and PR: NOTHING consumes the verdict"| HACS
```

The dotted edge is the one to read twice. On a `push`, a `pull_request` or the
Monday cron, `validate.yml`'s verdict goes nowhere — HACS reads tags and
releases directly and a red build blocks no install. Called as
`release-candidate.yml`'s `gates` job, the identical verdict decides whether a
world-readable prerelease comes into existence. §0a, §5.

---

## 2. Component → responsibility

| component | owns | notes |
|---|---|---|
| `const.py` | the **only** place upstream asset names, API URLs, limits and public URL paths are written down | `FLAVOR_ASSETS` is a hardcoded five-entry table. If upstream renames an asset, this file is the entire blast radius. |
| `github.py` | release **decisions**: version parsing, ordering, draft/prerelease/asset gates | No I/O, no Home Assistant import. Loaded standalone by `tests/test_logic.py`. |
| `coordinator.py` | the poll loop, option resolution, the auto-download trigger, download-progress fan-out, the 30-release cache | Reads options on every access (`options` then `data` then default), so a reload is not needed for a value to take effect — but the entry *is* reloaded on any option change. |
| `store.py` | **all** disk state and the **only** fetch of APK bytes | Owns `<config>/companion_apk/`: the `.apk` files and `index.json`. Both writes are atomic (`.part` → `os.replace`, `.json.tmp` → `os.replace`). |
| `http_views.py` | the **only** public surface: 4 views, plus the self-contained install page | Registered once per Home Assistant *process*, never unregistered. |
| `entity.py` | device identity and absolute-URL construction | `local_url()` tries the internal URL first, then external, then gives up and returns the bare path. |
| `update.py` | the Install button, progress, release notes, specific-version install | A projection of coordinator + store. Installs nothing on any device. |
| `sensor.py` | two read-only projections: newest upstream, newest mirrored | |
| `config_flow.py` | the **only** writer of the config entry; pre-flight validation against GitHub | Single instance, enforced twice (`_async_current_entries` and a `DOMAIN` unique id). |
| `__init__.py` | entry setup/teardown and the three services | Services are removed only when the last entry unloads. |
| `.github/workflows/validate.yml` | the **single definition of "every gate the product has"** | hassfest, HACS action, pytest, ruff. A CI signal for humans on its own triggers; the publisher's `gates` job when called. See §0a and §5. |
| `.github/workflows/release-candidate.yml` | the **only** thing in this repository that publishes an artifact | Nightly 03:23 UTC. Decides whether anything landed, calls the gates, packages `custom_components/companion_apk` as a zip, asserts the archive holds that and nothing else, scans it for house data and credentials, tags, publishes a prerelease, prunes to the newest 10. 498 lines, mostly rationale. See §3b. |
| `scripts/rc_version.py` | the candidate's version string, and the **only** place the ordering rule lives | `X.Y.Z-rc.<12-digit UTC minute>`. Refuses a manifest that already holds a prerelease rather than guessing. Pinned by `tests/test_rc_version.py`. |
| `brand/` + `scripts/render_brand_icon.py` | the integration's own icon, generated at build time | Not imported at runtime. The install page carries a hand-inlined copy of the SVG. |
| `docs/tablet-setup.md` | the consumer-side runbook (tap, ADB, automated ADB, rollback) | Describes behaviour outside this system's control. |
| `docs/releases.md` | the two-channel policy: what a candidate is, how to opt a controller in, and why `main` is never written to | The prose counterpart of §3b. |
| `hacs.json`, `manifest.json` | distribution and Home Assistant metadata | On `main` the `manifest.json` version is bumped by hand. At an `rc.*` tag it was bumped by the publisher, in a commit that is on no branch; see §3b and §6. |

### What is explicitly *not* part of this system

- **Any build step for the APK.** Nothing compiles, repackages, re-signs or
  rewrites the artifact. It is relayed byte-for-byte.
- **Any signature or checksum *verification*.** `grep -rn sha256 custom_components/`
  returns only sites that **compute** or **report** a hash. There is no
  comparison against an expected value anywhere in the repository. See §4.
- **Any workflow that fetches or republishes an APK.** There is none. See §0.
  `release-candidate.yml` publishes this repository's own Python source, and the
  word "release" in its name has nothing to do with the upstream release it
  mirrors.
- **Any release automation for a *stable* release of the integration.** The
  version bump on `main`, the tag and the non-prerelease GitHub release are
  still three manual steps with nothing checking that they agree. *Candidate*
  releases are fully automated; the two paths share no code. §6.
- **Any installation of a candidate.** The publisher packages and publishes.
  Nothing in it reaches a Home Assistant instance, and the per-controller beta
  opt-in is a human action inside HACS.
- **Anything that installs the APK on a device.** The mirror serves a file; the
  tablet installs it.
- **Any knowledge of what version a tablet is running.** The update entity
  compares mirror-vs-upstream, never device-vs-upstream.
- **Any Home Assistant state, token or configuration behind the public
  endpoints.** They serve exactly the public APK and its metadata.
- **Any external asset in the install page.** The icon is a `data:` URI, so the
  page renders on a tablet with no internet and cannot change under you.
- **Any upstream other than `home-assistant/android`**, and any flavor outside
  the five in `FLAVOR_ASSETS`.

### Which surfaces survive a component being removed

| removed | what still works |
|---|---|
| `http_views.py` | Entities, services and auto-download all keep working. The tablet loses every way to get the file over HTTP. Note the inverse: the routes **survive the config entry being unloaded** and answer `503` for the rest of the process's life. |
| `update.py` | Everything except the Install button, progress and release notes. |
| `sensor.py` | Everything else. |
| the poll (interval set to 168 h) | The services and the HTTP endpoints still work on demand; automatic discovery effectively stops. |
| `github.py` | Nothing. Every release decision in the codebase routes through it. |
| `store.py` | Nothing. It is both the fetcher and the sole owner of disk state. |
| `config_flow.py` | Nothing — the integration is config-entry-only, with no YAML path. |
| `.github/workflows/validate.yml` | **The whole product on the stable path, unchanged** — HACS does not read CI status, and a red build does not stop an install. But the **candidate channel stops entirely**: `release-candidate.yml`'s `gates` job is `uses: ./.github/workflows/validate.yml`, so an unresolvable path fails the run before anything is published. This row was "the whole product, unchanged" before `a64adaa` and that is no longer true. |
| `.github/workflows/release-candidate.yml` | Everything on the stable path. No candidate is ever published again, the existing prereleases and their tags stay where they are, and controllers on the beta channel simply stop being offered anything new. Nothing installed anywhere breaks. |
| `scripts/rc_version.py` | Everything except the publisher, which fails at the "work out the candidate's version" step and publishes nothing. No partial release: the tag and the asset come later in the same job. |
| `brand/` + `scripts/render_brand_icon.py` | The integration works and the **install page keeps its icon** (inlined in `http_views.py`). `tests/test_brand_icon.py` fails and the Settings UI falls back to the generic placeholder. |

---

## 3. The load-bearing path — upstream release to installed app

Every gate and transform between an upstream publish and an app running on a
tablet:

```mermaid
graph LR
    A["upstream build<br/>APK signed with the HA project key"] -->|"identity ESTABLISHED here"| B["GitHub release asset"]
    B -->|"gate 1: asset name must equal<br/>the FLAVOR_ASSETS entry for the flavor"| C["asset metadata<br/>browser_download_url and size"]
    C -->|"gate 2: not a draft;<br/>prerelease only if opted in"| D["ReleaseInfo"]
    D -->|"gate 3: is_newer beats the mirror,<br/>or an explicit version was named"| E["download decision"]
    E -->|"gate 4: HTTPS plus raise_for_status"| F["streamed bytes into file.part"]
    F -->|"gate 5: byte count equals asset size<br/>SKIPPED when the API reports size 0"| G["os.replace into file.apk"]
    G -->|"transform: SHA-256 COMPUTED,<br/>never compared to anything"| H["index.json entry"]
    H -->|"gate 6: Path.is_file only<br/>NO re-hash of the file"| I["FileResponse plus X-Apk-Sha256"]
    I -->|"plain HTTP, no auth by default"| J["tablet download"]
    J -->|"identity CHECKED here:<br/>signature vs the installed app"| K["installed app"]
```

Four properties of this chain decide whether the mirror is trustworthy, and
three of them are the opposite of what the surface suggests.

### 3.1 Where identity is established — and where it is not

| place | what happens | cryptographic? |
|---|---|---|
| upstream build | the APK is signed with the Home Assistant project's key | **yes** — and it happens in `home-assistant/android`, not here |
| `api.github.com` | metadata arrives over TLS; GitHub's CA chain is the only authority | transport only |
| the asset download | bytes arrive over TLS from a redirect target; no pinning | transport only |
| `store.async_download` | `raise_for_status`, then a byte-count equality check against `asset.size` | **no** |
| `index.json` | SHA-256 of the bytes that arrived is recorded | **no** — it is a *description*, not a check |
| serving (`_apk_response`) | `Path.is_file()`, then stream the file | **no** |
| the tablet | **Android's package installer verifies the APK signature** against the installed app's, or against the user's trust decision on a first install | **yes** |

**The mirror does not establish identity. It preserves bytes and reports a hash
of them.** Identity is established upstream at signing and checked downstream at
install. Everything in between is a transparent, unverifying relay.

This is the single most important fact in the document, and it is
counterintuitive precisely because `manifest.json`, the install page and the
`X-Apk-Sha256` header all *look* like provenance. They are not. A SHA-256 that
you compute yourself over bytes you just accepted, and then publish next to
those same bytes, proves nothing about where they came from — it only lets a
consumer confirm the transfer was not corrupted in the last hop.

What the hash **is** genuinely good for: `docs/tablet-setup.md` tells you to
`curl` `manifest.json` and `sha256sum` the download, which detects LAN-side
corruption or truncation on the HA-to-tablet hop. That is a real property. It is
just not provenance.

### 3.2 Where an artifact could be substituted

Ranked by how little the attacker needs.

| # | substitution point | what it takes | does the published SHA-256 give it away? |
|---|---|---|---|
| 1 | **the LAN hop** — the endpoints are plain HTTP and unauthenticated by default, and the documented flow is `http://homeassistant.local:8123/...` | ARP or DNS spoofing on the tablet's network | No. The attacker serves their own hash too. Android's signature check still blocks *replacing* a GitHub-signed install, but a **first** install is accepted once the user allows unknown apps. |
| 2 | **the mirror directory** — `<config>/companion_apk/` | write access to the Home Assistant config dir | **No, and this is the sharp edge.** The serving path checks `Path.is_file()` and never re-hashes. Swap the `.apk` and `manifest.json` plus `X-Apk-Sha256` keep reporting the **original** hash. The header describes the download event, not the file in the response body. |
| 3 | **`index.json`** — same directory | same as #2 | `filename` is sanitised by `_sanitize_component` when it is **written**, never when it is **read**. A hand-edited `index.json` whose `filename` escapes the directory is accepted by `MirroredApk.from_dict`, passes the `is_file()` check and is streamed with an APK content type. Reasoned from the code, not attempted — see §8. |
| 4 | **TLS interception** on the HA host's egress | a CA the host trusts, plus a position on the path | No. No pinning, no expected hash, so a successful intercept produces an accepted artifact whose recorded hash matches the substituted bytes. |
| 5 | **the upstream release asset** | control of the upstream release | No. A GitHub release asset can be deleted and re-uploaded under the same name on the same tag. Whatever bytes sit behind the URL at fetch time are what gets mirrored. |

#2 and #3 need write access to the Home Assistant config directory, which is
already a full compromise of Home Assistant — they are defence-in-depth notes,
not new attack surface. They matter because the *documented verification
procedure* (`sha256sum` against `manifest.json`) silently stops detecting
anything in exactly that case, and because that is not obvious from reading the
feature list.

One genuine mitigation is already in place, by accident of ordering: an
already-mirrored version is **never re-fetched** (`store.py` returns the
existing entry early), so a re-uploaded upstream asset for a version already on
disk cannot replace the local copy. The flip side is that it also cannot deliver
a legitimate upstream re-roll of the same version number.

### 3.3 Direction asymmetries

**The GitHub token goes one way only.**

```mermaid
graph LR
    OPT["github_token option"] -->|"Authorization: Bearer"| API["api.github.com<br/>raises the 60/hour anonymous limit"]
    OPT -.->|"deliberately NOT sent:<br/>the asset URL redirects to another host"| CDN["release-assets.githubusercontent.com"]
    CDN -->|"always anonymous"| DL["the download succeeds or fails<br/>independently of the token"]
```

So adding a token fixes rate-limited *discovery* and changes nothing about the
*download*. It also means a private release asset could never be mirrored. The
asymmetry is intentional and commented in `store.py`.

**The recorded hash describes the past, the response body describes the
present.**

```mermaid
graph LR
    DL["the download event"] -->|"SHA-256 of the bytes that arrived"| IDX["index.json sha256"]
    IDX -->|"reported verbatim, no re-check"| PUB["manifest.json<br/>X-Apk-Sha256<br/>install page<br/>service response"]
    FILE["the file on disk right now"] -->|"streamed byte-for-byte"| BODY["HTTP response body"]
    FILE -->|"NEVER re-hashed on serve"| GAP["the two can diverge<br/>with no error anywhere"]
    IDX --> GAP
```

**`latest.apk` is flavor-filtered; `/apk/{version}` is not.** The versioned view
resolves through `store.get(version)` with no flavor argument, so if two flavors
are on disk — possible after switching the option, because a flavor-scoped purge
leaves other flavors untouched — a versioned URL can hand out a build for a
flavor the entry is no longer configured for. `latest.apk` cannot.

**The poll that triggers a download reports the state from before it.**
`_async_update_data` spawns the download as a background task and returns a
snapshot carrying the *old* `mirrored` value. The mirrored sensor only moves when
the download finishes and calls `async_set_updated_data`. Never conclude failure
from the refresh that started the work.

**`installed_version` is the mirror, not any device** — and when the mirror is
empty it is the string `"none"`, not `None`, so Home Assistant renders the
entity as available and keeps the Install button clickable in exactly the case
where it is needed.

**`requires_auth` is always `False`; the auth option is enforced in the
handler.** All four views read `request["hass_user"]` themselves, so toggling
**Require Home Assistant authentication** takes effect without a restart and
without changing route registration.

---

## 3b. The second load-bearing path — a commit on `main` to an installed candidate

New at `a64adaa`. This path moves **this repository's own Python source**, never
the APK, and unlike §3 it runs entirely on GitHub's infrastructure under a
GitHub Actions identity.

```
 ══════════ GitHub Actions — release-candidate.yml, 03:23 UTC nightly ══════════

 (1) decide — "is there anything to release?"
     ┌──────────────────────────────────────────────────────────────────┐
     │ gate 1: github.ref must be refs/heads/main, else the run FAILS   │
     │ newest refs/tags/v*-rc.* BY CREATORDATE — not by name, because   │
     │   the version base can move 1.1.1 ▸ 1.2.0 and will not sort      │
     │ base = <that tag>^ — the main commit the candidate was cut from  │
     │ cut  = (base ≠ main's tip) OR force=true                         │
     └─────────────┬──────────────────────────────────┬─────────────────┘
       cut = false │                                  │ cut = true
                   ▼                                  │
       ┌──────────────────────┐                       │
       │ nothing-to-do job    │                       │
       │ one checkout, and    │   (2) gates — uses:   │
       │ zero bytes published │   ./.github/workflows/│
       └──────────────────────┘   validate.yml        ▼
                                  ┌─────────────────────────────────┐
                                  │ gate 2: hassfest · HACS ·       │
                                  │ pytest · ruff, on MAIN'S TIP    │
                                  │ token: contents: read only      │
                                  └───────────────┬─────────────────┘
                                                  │ all four green
 (3) publish — the only contents: write job       ▼
     ┌──────────────────────────────────────────────────────────────────┐
     │ version  rc_version.py ▸ X.Y.Z-rc.<12-digit UTC minute>          │
     │ bump     manifest.json rewritten and COMMITTED — not to a branch │
     │ package  git archive <bump commit> ▸ tar ▸ zip (git-tracked only)│
     │ gate 3   archive holds EXACTLY the tracked component — an        │
     │            allowlist, so a file added elsewhere cannot ride      │
     │ gate 4   archive == the tree the gates ran on, byte-for-byte,    │
     │            minus manifest.json; manifest equal minus "version"   │
     │ gate 5   no private IP, ha_binding, JWT or PRIVATE KEY in it     │
     │ notes    SHA-256 computed HERE, published beside its own bytes   │
     │ tag      git push origin refs/tags/<tag> — AND NOTHING ELSE      │
     │ publish  gh release create --prerelease <asset>                  │
     │ prune    keep newest 10 releases; TAGS ARE KEPT; failure warns   │
     └──────────────────────────────┬───────────────────────────────────┘
                                    │ world-readable, permanently
 ═══════════════════════════════════╪══════════════════════════════════════════
                                    ▼
                   ┌───────────────────────────────────┐
                   │ HACS, per controller              │
                   │ "Show beta versions" OFF (default)│
                   │   ▸ the candidate is never offered│
                   │ ON ▸ installs THE TAG'S TREE —    │
                   │   a commit that is on no branch   │
                   └─────────────────┬─────────────────┘
                                     │ a human restarts Home Assistant
                                     ▼
                  config/custom_components/companion_apk
```

```mermaid
flowchart TB
    MAIN["a commit lands on main"] -->|"03:23 UTC cron, or dispatch"| D
    D{"decide:<br/>main's tip vs the newest rc tag's parent"}
    D -->|"same, and force is false"| NOP["nothing-to-do job<br/>zero bytes published"]
    D -->|"different, or force"| G["gates: validate.yml<br/>hassfest, HACS, pytest, ruff<br/>run on main's tip, contents read"]
    G -->|"any one red"| STOP["no candidate exists"]
    G -->|"all four green"| V["rc_version.py<br/>X.Y.Z-rc.minute"]
    V --> B["bump manifest.json<br/>and COMMIT it"]
    B --> P["package: git archive of the<br/>bump commit into a zip"]
    P --> S["3 scans: exact allowlist, equal to<br/>the gated tree, no house data"]
    S -->|"any scan fails"| REFUSE["refuse to publish"]
    S -->|"clean"| N["notes: SHA-256 computed here"]
    N --> T["git push refs/tags/TAG only<br/>main is NEVER written to"]
    T --> R["gh release create --prerelease"]
    R --> PR["prune to the newest 10<br/>tags retained"]
    R --> H["HACS, per controller"]
    H -->|"beta opt-in OFF, the default"| NEVER["never offered"]
    H -->|"beta opt-in ON"| INST["installs the tag's tree"]
```

**🔴 Gates 3, 4 and 5 exist because this repository is public**, and the workflow
treats that as a gate rather than a note: a release asset here is world-readable
permanently and deleting the release does not unpublish what has already been
fetched. All three assert on the **archive**, not on the repository, because the
archive is what gets published.

**Where the allowlist actually is, which is not where the comment puts it.** The
workflow calls gate 3 "an allowlist … so a file added anywhere outside the
component cannot ride along". The exclusion is real, but gate 3 is not what
performs it — `git archive HEAD custom_components/companion_apk` is. That single
path argument is the allowlist, and `git archive`'s tracked-only semantics are
what keep a stray `__pycache__`, a downloaded `.apk` or an editor backup out.
Gate 3 then compares the zip's entries against `git ls-tree` of **the same
ref the zip was built from**, so what it verifies is that the packaging step did
what it was told. That is worth having — it is the assertion that catches the
packaging step being edited wrongly — but it is a *verification of* the
allowlist, not the allowlist.

The consequence is the sharp edge on this path:

> A file committed **inside** `custom_components/companion_apk/` is tracked, so
> it appears in the archive *and* in `git ls-tree`, *and* in the gated tree.
> **Gates 3 and 4 both pass.** Gate 5 — the content scan for private addresses,
> house-data filenames, JWTs and private keys — is the only thing standing
> between that file and a permanent public release.

Gate 5 is therefore load-bearing alone, not one of three. The mitigation is that
`tests/test_release_candidate_workflow.py::test_the_component_as_committed_passes_the_scan`
runs gate 5's own patterns over the component on every push, so the same content
turns a pull request red long before 03:23. Deleting that one test would move
the only check to a 3am cron.

### 3b.1 Where a candidate's identity is established — and where it is not

The same shape as §3.1, and the same disappointment at the end of it.

| place | what happens | cryptographic? |
|---|---|---|
| the gates | four checks pass on `main`'s tip | **no** — a verdict about a tree, not a signature over it |
| `package` | `git archive` of the bump commit, git-tracked paths only | **no** |
| gate 4 | the archive is diffed against the gated tree | **no**, but it is the strongest link on this path: it ties the published bytes to the tree the gates actually ran on |
| `notes` | SHA-256 of the zip is computed and written into the release body | **no** — computed in the same run, over the same bytes, by the same identity. It is a *description* |
| GitHub, on upload | GitHub records its own `digest` for the asset | transport and storage integrity only |
| HACS, on install | reads the tag's source tree over HTTPS | transport only |

**Nothing on this path is signed.** There is no `attestations: write`, no
Sigstore step, no provenance attestation, and no commit or tag signature — the
tag is annotated by `github-actions[bot]`, not signed. The digest in the notes
protects a consumer against a corrupted or truncated download and against
nothing else, exactly as `X-Apk-Sha256` does in §3.1.

### 3b.2 Where a candidate could be substituted

| # | substitution point | what it takes | does the published digest give it away? |
|---|---|---|---|
| 1 | **the release asset, replaced in place** | `contents: write` on this repository — the owner, or anything holding an Actions token with that scope | **No.** GitHub's API reports `"immutable": false` for the one candidate that exists, so the asset can be deleted and re-uploaded under the same name on the same tag. The digest in the notes is static text in the release body and would simply go stale. This is the Pipeline B twin of §3.2 #5 |
| 2 | **the release body** | same as #1 | n/a — the body *is* the digest. Editing it is editing the claim |
| 3 | **a mutable action ref inside the gate** — *not* a substitution, and listed here because it is the one people expect to be | control of `home-assistant/actions`, `hacs/action`, or the `v7` tag of `actions/checkout` / `actions/setup-python` | n/a. `gates` and `publish` are separate jobs on separate ephemeral runners, each doing its own checkout, so a compromised gate action **cannot reach the bytes that get published**. What it can do is return green when it should return red — removing the gate rather than altering the artifact — and act with whatever token its job holds. §5.3 |
| 4 | **the tag, re-pointed** | `contents: write` plus a force-push of the tag | No, and worse: HACS installs the *tag's* tree, so re-pointing a tag changes what a controller installs while the version string stays identical. The `-rc.<minute>` scheme makes versions unique per tree, which is what makes this detectable at all — but only if somebody compares |

#1, #2 and #4 all require `contents: write`, which is the repository owner's own
authority — they are defence-in-depth notes, not new attack surface. They matter
because the *documented verification procedure* in `docs/releases.md` is
`sha256sum -c` against a digest that lives in an editable release body, and that
is not obvious while reading it.

### 3b.3 Direction asymmetries on this path

**The gates run on one tree; the artifact is built from another.** `gates` runs
on `main`'s tip (`GITHUB_SHA`). `package` runs `git archive` on the *bump
commit*, which is a child of that tip. Those are genuinely different trees, and
the only thing closing the gap is gate 4, which diffs them and allows exactly
one file to differ by exactly one field:

```mermaid
flowchart LR
    TIP["main's tip<br/>the tree the gates ran on"] -->|"diff -r -x manifest.json<br/>must be EMPTY"| BUMP["the bump commit<br/>the tree that ships"]
    TIP -->|"manifest.json minus the version key<br/>must be EQUAL"| BUMP
    BUMP -->|"git archive, tracked paths only"| ZIP["the published zip"]
```

Remove gate 4 and the publisher would still work, still be green, and would
publish whatever the bump step happened to leave in the workspace.

**The publisher writes a commit and pushes a tag; those are not the same
reach.** `git push origin refs/tags/<tag>` carries the bump commit to the remote
without putting it on any branch. So the commit exists, GitHub serves it, HACS
installs from it — and `git log main` never shows it. `main` keeps the plain
version a human set. A test pins this (`test_the_publisher_never_writes_to_main`
asserts every `git push` in the file targets `refs/tags/`).

**`decide` reads tags; `prune` deletes releases.** The prune deliberately keeps
the tag when it deletes a release, so change detection keeps working on
candidates whose assets are long gone. An old `rc.*` tag with no release behind
it is housekeeping, not a fault. The converse would break the loop: delete the
tags and the next run would see "no candidate has ever been published" and
republish the current tip.

**A failed prune does not fail the run.** `gh release delete || echo
"::warning::"` — by that point the candidate is published and installable, and
the workflow refuses to turn a housekeeping miss into a red build. Related
bound: `gh release list --limit 200`, so pruning only ever considers the newest
200 releases.

**`force` does not bypass the branch guard.** The `force` input only overrides
"main's tip is already in a candidate". The `refs/heads/main` check runs first
and unconditionally, so `force=true` from a feature branch still fails the run.
The comment in the file says this exists because a sibling product published a
candidate off an unmerged PR.

### 3b.4 What this path has actually done, once

One candidate exists. Everything in this sub-section was checked on
2026-12-04 against that candidate, and it is the only **measured** provenance on
either pipeline in this repository:

| claim | how it was checked | result |
|---|---|---|
| the tagged commit is on no branch | `git branch -a --contains fd1859b` | empty — ✅ |
| the tag's parent is the `main` tip it claims | `git rev-parse v1.1.1-rc.202611301345^` vs `origin/main` | both `a64adaa` — ✅ |
| the shipped tree equals the gated tree | `git diff a64adaa fd1859b -- custom_components/companion_apk` | `manifest.json` only — ✅ |
| the manifests differ only in `version` | both parsed, `version` popped, compared | equal; `1.1.0` → `1.1.1-rc.202611301345` — ✅ |
| the asset's bytes match its own published digest | downloaded the 62 748-byte asset, `sha256sum` | `44fca699…aab14`, matching both the release body and GitHub's recorded asset digest — ✅ |
| the asset holds exactly the tag's tracked component | all 16 entries compared byte-for-byte against `git show <tag>:<path>` | identical, 16/16 — ✅ |
| the asset carries the candidate's version | `manifest.json` read out of the zip | `1.1.1-rc.202611301345` — ✅ |
| the three scans do what they claim | patterns extracted from the workflow and run against the 5 addresses they must catch, the 5 version strings they must not, and the committed component | 14/14 — ✅ |

What that does **not** establish: that the gates were green (the run's logs were
not read), that the archive was built by the code in the file rather than
reconstructed to match, or anything about a controller. See §8.

---

## 4. Per-component in / out

| component | reads | publishes | over which interface |
|---|---|---|---|
| `config_flow.py` | the user's form input; a live release list from `api.github.com` as a pre-flight | the config entry's `data` / `options` | Home Assistant config-flow UI; HTTPS out |
| `coordinator.py` | the entry's options; the newest 30 release payloads | `CompanionApkData(latest, mirrored)`; progress percentages; a background download task | `DataUpdateCoordinator` listeners; HTTPS out to `api.github.com` |
| `github.py` | raw release dicts | `ReleaseInfo`, or `None` | in-process function calls only |
| `store.py` | `index.json`; the asset URL; `version_code.txt` | the `.apk` files; `index.json`; `MirroredApk` records | filesystem; HTTPS out to the asset host |
| `update.py` | coordinator snapshot; store state; progress callbacks | `installed_version`, `latest_version`, `release_url`, release notes, `local_url`, `install_page`, `version_code`, `sha256` | Home Assistant entity + update platform |
| `sensor.py` | the same two sources | upstream version and its attributes; mirrored version with filename, size, SHA-256, `versionCode`, `mirrored_at`, `available_versions`, `mirror_path` | Home Assistant entity state |
| `http_views.py` | the loaded entry's coordinator (resolved per request, never captured); store files and records | the HTML install page; APK bytes with `X-Apk-Version` / `-Sha256` / `-Flavor`; `manifest.json` | Home Assistant's HTTP server, `/api/companion_apk/*` |
| `__init__.py` | service-call data | `download` and `purge` return a response; `refresh` does not | Home Assistant service registry |
| `validate.yml` | the repo at the pushed commit, or at the publisher's commit when called; live hassfest and HACS schemas | a pass/fail status — and nothing else, *except* that when called it is what the `publish` job waits on | GitHub Actions, now including `workflow_call` |
| `release-candidate.yml` | `main`'s tip; the creation date and parent of every `v*-rc.*` tag; `manifest.json`; the gate verdict; `gh release list` | an annotated tag, a prerelease carrying a zip asset and generated notes, and the deletion of releases past the newest 10 | GitHub Actions; a pushed tag ref and the GitHub API via `gh` |
| `scripts/rc_version.py` | `manifest.json`'s version, the tag list on stdin, the build minute | one version string on stdout | a subprocess in the publisher; `importlib` in `tests/test_rc_version.py` |

---

## 5. Trust and permission boundary of the two CI workflows

Two workflows now, and the interesting part is how differently they are
configured.

### 5.1 `validate.yml` — four independent jobs on `ubuntu-latest`

| property | value | consequence |
|---|---|---|
| triggers | `push` (any branch), `pull_request`, `schedule` Mon 04:00 UTC, `workflow_dispatch`, **`workflow_call`** | The weekly run exists to catch drift with no commit — see §6. `workflow_call` is new at `a64adaa` and is what makes this file the publisher's gate. |
| `permissions:` block | **absent** | On its own triggers the `GITHUB_TOKEN` gets the **repository/organisation default**, which is a GitHub *setting*, not a file in this repo. Not determinable from here; §8 marks it never probed. |
| `secrets.*` references | **zero** | Nothing in the pipeline needs a secret, so there is nothing for a fork PR to exfiltrate. |
| fork-PR trigger | `pull_request`, **not** `pull_request_target` | **Still the load-bearing line.** Fork code runs against the merge ref with a read-only token, no repository secrets and no push ability. Changing this one word to `pull_request_target` would run untrusted fork code with the base repo's token and secrets. |
| write side effects | **none** — no release, no publish, no commit, no artifact upload, no deploy | |
| anything downstream consuming the result | **nothing on its own triggers; the publisher's `publish` job when called** | HACS reads the repo's tags and releases directly, so a red build does not block an install — but it does stop a candidate existing. §0a. |
| action pinning | `home-assistant/actions/hassfest@master`, `hacs/action@main` — **mutable branches**; `actions/checkout@v7`, `actions/setup-python@v7` — mutable tags; `astral-sh/ruff-action@v4.1.0` — the only patch-pinned one | Third-party code can change under four of the five refs with nobody acting, **and this is the half of CI that gates a published artifact**. §6. |
| `persist-credentials` | not set, so **`true`** | Every checkout leaves a git credential in the workspace `.git/config` before the mutable third-party actions run in it. Its scope is the repository default — unprobed. |

### 5.2 `release-candidate.yml` — the publisher

| property | value | consequence |
|---|---|---|
| triggers | `schedule` 03:23 UTC, `workflow_dispatch` with a `force` boolean | No `push` trigger at all, so landing a commit does not publish anything until the next night. |
| branch guard | the `decide` job hard-fails unless `github.ref == refs/heads/main` | A `workflow_dispatch` from a feature branch cannot put unreviewed code into a world-readable release. `force` does not bypass it; §3b.3. |
| workflow-level `permissions:` | **`contents: read`** | `decide` and `gates` never hold a credential that can write to the repository. |
| job-level `permissions:` | **`contents: write` on `publish` alone** | The write capability exists for exactly one of the four jobs. |
| `secrets.*` references | `secrets.GITHUB_TOKEN`, twice, in `publish` only | The automatic token, not a configured secret. Nothing custom to leak. |
| fork exposure | **none** — no `pull_request` or `pull_request_target` trigger | Fork code has no path into this workflow at all. |
| action pinning | **all three external action references pinned to a 40-character commit SHA**, version in a trailing comment (`actions/checkout` twice, `actions/setup-python` once) | Nothing third-party can change under this workflow with nobody acting. The fourth `uses:` is the local path to `validate.yml`, which is not pinned and cannot be — and that is where the mutable refs live. |
| `persist-credentials` | `false` on the `decide` checkout, **`true`** on the `publish` checkout, deliberately and with a comment | `publish` needs the credential to push the tag. It pushes `refs/tags/...` and nothing else. |
| concurrency | `group: release-candidate`, `cancel-in-progress: false` | A nightly run and a manual run cannot both cut a candidate for the same tip. |

### 5.3 The asymmetry between them

```mermaid
graph TB
    subgraph untrusted["Untrusted: a fork pull request"]
        FORK["pull_request from a fork<br/>read-only token, NO repository secrets<br/>NO path into the publisher"]
    end
    subgraph trusted["Trusted: a push, or the nightly cron on main"]
        PUSH["push or workflow_dispatch<br/>token: repo/org default scope"]
        CRON["schedule 03:23 UTC on main<br/>token: contents read"]
    end
    subgraph val["validate.yml - 4 jobs, MUTABLE action refs, no permissions block"]
        H["hassfest"]
        HC["HACS action"]
        T["pytest"]
        R["ruff"]
    end
    subgraph pub["release-candidate.yml - SHA-pinned, contents write in publish only"]
        DEC["decide: main-only guard"]
        PUBJ["publish: tag plus prerelease"]
    end
    FORK --> val
    PUSH --> val
    CRON --> DEC
    DEC -->|"cut is true"| val
    val -->|"all four green"| PUBJ
    val -.->|"on push or PR: nothing consumes this"| NONE["nothing downstream"]
    PUBJ --> OUT["a world-readable prerelease<br/>permanent once fetched"]
```

Read that diagram's shape rather than its boxes. **The hardened workflow calls
the unhardened one, and the unhardened one is the gate.** Every action in
`release-candidate.yml` is SHA-pinned and its token is scoped per job; the four
jobs it depends on to decide whether to publish run `@master`, `@main` and `@v7`
and carry no `permissions:` block.

Be precise about what that does and does not expose, because the obvious reading
is wrong in both directions:

- **It is not a path to the artifact.** `gates` and `publish` are separate jobs.
  Each runs on its own ephemeral runner and does its own `actions/checkout`, so
  nothing a gate action does to its workspace can reach the zip. The zip is
  built by `git archive` from committed objects in `publish`'s own checkout, and
  the bump step `git add`s exactly one file. A compromised gate action cannot
  substitute bytes.
- **It is a path to the gate itself.** What a compromised gate action can do is
  exit 0 when it should have failed. `publish` only ever learns "the `gates` job
  succeeded"; it does not re-run or attest anything. So the failure mode is the
  gate silently ceasing to gate, and a candidate going out unvalidated — which
  nothing downstream would notice, because §3b's chain ties the artifact to the
  *gated tree*, not to a *passing verdict*.
- **On a `push` the same actions hold a wider token.** The `gates` job declares
  no `permissions:`, so when called it inherits the publisher's workflow-level
  `contents: read`. On `push` and `pull_request` the identical four jobs take the
  repository/organisation default, with `persist-credentials` left at `true`. So
  the mutable third-party code runs with *more* authority on the advisory path
  than on the one that publishes. The inheritance half of that is GitHub's
  reusable-workflow semantics rather than anything stated in this repository, and
  §8 marks it inferred; the repository default is unprobed either way.

For `validate.yml` the boundary still holds **by absence rather than by
configuration** — no secrets, no write effects. It would be broken by adding a
secret, adding a write permission, or switching to `pull_request_target`. For
`release-candidate.yml` the boundary holds **by configuration**, which is the
stronger position, and the gap between the two is the finding of this section.

**Pending, not landed:** two open pull requests — #2 on
`release-candidate-channel` and #3 on `pin-validate-workflow` — both pin
`validate.yml`'s actions to SHAs and add `permissions: contents: read` and
`persist-credentials: false`, which would close exactly this gap. Neither is
merged at `a64adaa`, and they are competing duplicates, so this section
describes the repository as it actually stands. When one lands, §5.1's last
three rows and §5.3 are the parts to revise.

---

## 6. Change exposure

### Changes that happen with nobody acting

| what changes | trigger | window |
|---|---|---|
| **the mirrored APK, and the deletion of an older one** | upstream publishes a release and `auto_download` is on (**the default**) | ≤ the scan interval, default 6 h. No approval step. The purge to `keep_versions` (default 2) runs in the same lock. |
| **release-notes text rendered in the Home Assistant frontend** | upstream edits a release body | next poll. Upstream-controlled Markdown, rendered in the HA UI. |
| **which release is "latest"** | upstream publishes, retags or deletes a release | next poll |
| **this repository's own published releases** | `release-candidate.yml`'s 03:23 UTC cron, whenever anything has landed on `main` since the last candidate | ≤ 24 h after a merge. No approval step and no human in the loop. The result is a **world-readable, permanent** prerelease. A quiet day publishes nothing, which is the design and not a broken schedule. |
| **which old candidates still have a downloadable asset** | the same nightly run prunes to the newest 10 | each run. The *tags* are kept deliberately, so a pruned candidate is still rebuildable and change detection still works. |
| **what a beta-channel controller is offered** | a candidate appearing; it is offered as an available update in HACS | next HACS refresh. Being offered is not being installed — HACS does not auto-install, so this stops at a notification. |
| **hassfest / HACS verdict** | both actions validate against **live** upstream schemas | any run, including the weekly cron with no commit |
| **what four of the five CI actions actually execute** | `@master`, `@main` and `@v7` are mutable refs in `validate.yml` | any run — **including the nightly run that publishes an artifact**, because `validate.yml` is the publisher's gate. §5.3 |
| **the Python version CI tests on** | `python-version: "3.14"` is pinned, and `requirements-test.txt` pins `pytest-homeassistant-custom-component==0.13.375` exactly (plus a `habluetooth<10` ceiling) | **nothing drifts here.** The cost is the mirror image: a breaking change in a newer Home Assistant is invisible until someone bumps that pin; Dependabot now opens that bump weekly. |

### What has no rollback

| thing | why |
|---|---|
| **a purged APK** | the file is deleted. Re-fetching works only while that version is still inside the newest 30 releases (`RELEASES_PAGE_SIZE`); after that the version is gone from the mirror's reach entirely. |
| **an Android install** | Android enforces a monotonic `versionCode`. Downgrading requires an uninstall, which clears app data. |
| **the first switch away from a Play Store or F-Droid build** | different signing key, so the existing app must be uninstalled; its local settings and Home Assistant login are lost. One-way. |
| **a mutable-ref action that changed behaviour** | nothing records which commit of `hassfest@master` a past green run used. A previously green commit cannot be re-validated identically. |
| **the integration's own *stable* version** | the `manifest.json` bump on `main`, the tag and the non-prerelease GitHub release are three manual steps with no workflow behind them and no check that they agree. A tag pointing at a commit whose `manifest.json` says something else is possible and would not be caught. Candidates are immune to this: the publisher bumps, verifies the bump landed, and tags in one job. |
| **a published candidate** | the zip is on a public repository. Deleting the release does not unpublish what has already been fetched, and the asset for the one candidate that exists reports `"immutable": false`, so it can also be *replaced* in place. The digest in its notes is static text that would not notice. §3b.2 |
| **a candidate version number** | `X.Y.Z-rc.<UTC minute>` is unique per tree by construction, and `rc_version.py` refuses a manifest that already holds a prerelease rather than guessing. There is no counter and no state file to roll back, which is the point — but it also means a minute can never be reused, so a rebuild of the same tree gets a different version. |

---

## 7. Failure attribution

| symptom | suspect | why |
|---|---|---|
| update entity shows installed `none` | **not a fault** | nothing mirrored yet; `"none"` is deliberate so the Install button stays clickable |
| mirrored version lags upstream for one cycle after a release | **not a fault** | the poll spawns the download as a background task and returns the pre-download snapshot; §3.3 |
| `404` from `/latest.apk` | `store.py` | nothing mirrored **for the configured flavor**. Another flavor on disk does not satisfy `latest.apk` — but it may satisfy `/apk/{version}` |
| `401` from any endpoint | configuration | **Require Home Assistant authentication** is on; the request carried no token or session |
| `503` from any endpoint | the config entry, not the install | views outlive the entry for the life of the process, so `503` means "entry not loaded", never "integration absent" |
| `latest_release` sensor unknown, log says "No release of home-assistant/android publishes …" | `const.py` vs upstream | the hardcoded `FLAVOR_ASSETS` name no longer matches what upstream ships, or the flavor was mis-set |
| update entity stuck on an old version | GitHub rate limit | 60 requests/hour anonymously. The coordinator raises a clean `UpdateFailed` **only when the response body contains the literal text "rate limit"**; any other 401/403 surfaces as a generic HTTP error |
| config flow says "GitHub rejected the token" with no token configured | **not a fault, but misleading** | the config flow maps **any** 401/403 to `invalid_auth`, including a plain anonymous rate limit. The `strings.json` text names both causes for exactly this reason |
| the API works but downloads fail every time | the asset-host hop | the token is deliberately not sent there, and the host differs — check egress filtering and DNS for `release-assets.githubusercontent.com` |
| "App not installed" / `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | **not a fault** | signing key differs from the Play Store or F-Droid build; uninstall first |
| the tablet refuses an older version | **not a fault** | Android enforces a monotonic `versionCode` |
| a served APK's real hash differs from `X-Apk-Sha256` | the mirror directory | the header comes from `index.json`, not from the file being served; §3.2 #2 |
| an older version vanished from `manifest.json` → `available` | the purge | `keep_versions`, default 2, applied **per flavor** — not 2 in total |
| `version_code` is `null` for a mirrored APK | **not a fault** | `version_code.txt` was absent from the release, or that one fetch failed; it is best-effort and logged at debug only |
| CI turns red with no code change | a mutable-ref action, or a live upstream schema | `hassfest@master` / `hacs/action@main`; the weekly cron exists to surface this. Note the second consequence: the same failure also stops that night's candidate |
| `tests/test_brand_icon.py` fails after an icon edit | the generated PNGs or the inlined SVG | re-run `scripts/render_brand_icon.py`, and update `http_views.ICON_SVG` to match `brand/icon.svg` |
| no candidate was published last night | **usually not a fault** | nothing landed on `main` since the last one. Look for the `nothing-to-do` job having run; `decide` compares `main`'s tip against the newest `rc.*` tag's **parent**, so a quiet day is silent by design. §3b |
| an `rc.*` tag exists with no release behind it | **not a fault** | the prune keeps tags and deletes only the release and its asset. That is what lets change detection keep working and the tree stay rebuildable |
| a candidate's commit is not on `main`, and `git log main` has never heard of it | **not a fault — this is the design** | the bump commit hangs off the tag and is pushed as a tag ref only. §0a, §3b.3 |
| a controller reports a version like `1.1.1-rc.202611301345` | **not a fault** | somebody enabled **Show beta versions** for this repository on that controller. It is a per-repository, per-controller setting; no other controller is affected |
| a controller is never offered a candidate | **not a fault** | the beta opt-in is off, which is the default. Candidates are prereleases precisely so this is the normal case |
| the publisher fails at "work out the candidate's version" | `manifest.json` on `main` | it holds a prerelease version, which means a candidate's bump reached `main` somehow. `rc_version.py` refuses to guess; a human has to set a plain `X.Y.Z` |
| the publisher fails the "Nothing of the house" step, gate 5 | content committed **inside** `custom_components/companion_apk/` | a private address, a house-data filename, a JWT or a private key in the component. Gates 3 and 4 pass on it — see §3b — so gate 5 is the only check that fires. `tests/test_release_candidate_workflow.py` should have failed on the pull request first; if it did not, that test is the thing to look at |
| the publisher fails gate 3 or gate 4 | the packaging step, not the repository contents | both sides of those comparisons derive from the same tree, so a mismatch means `git archive`, the tar/zip round trip or the bump step stopped doing what it was told. Adding a file to the repository does not cause this |
| `workflow_dispatch` of the publisher fails immediately | the branch you dispatched from | candidates are cut from `main` only, and `force` does not bypass that. Merge first |
| the digest in a release's notes does not match the asset you downloaded | the release, not the download | the notes are editable text and the asset is replaceable; §3b.2. Compare against GitHub's own recorded asset digest before concluding the download was corrupted |

---

## 8. Confidence — what was measured, what was only read, what was never probed

Because this diagram was derived from a repository and not from a live
installation, the three levels mean:

- **measured** — a check was run in this revision's session and its output read.
  Dated per row: 2026-11-19 for the §3 mirror rows, 2026-12-04 for everything
  about §3b.
- **observed-only** — read directly out of the source or config at `a64adaa`.
  Deterministic and checkable, but not exercised.
- **inferred** — not present in this repository. Derived from upstream
  behaviour, the GitHub platform, the Android platform or this repo's prose.

**How the tests were run on 2026-12-04, stated plainly because it changes what
the word "measured" is worth here.** There is no `pip`, no `ensurepip` and no
pytest on this host, so the real test runner could not be installed. The two
suites that need only the standard library — `tests/test_logic.py` and
`tests/test_rc_version.py` — were executed through a **minimal stand-in for
pytest** providing `mark.parametrize`, `raises`, `importorskip` and `fixture`.
The assertion bodies are the repository's own and really ran; the collector was
not pytest, so a pytest-specific behaviour could in principle differ.
`tests/test_integration.py` and `tests/test_brand_icon.py` import Home
Assistant, and `tests/test_release_candidate_workflow.py` needs PyYAML — none of
those could be installed, so all three are **read, not run**. For the publisher
suite, rather than claim it, its load-bearing assertions were **reproduced
independently** against patterns extracted from the workflow file itself; that
is what the gate rows below rest on. CI runs all five on every push.

| edge | status |
|---|---|
| release list → `ReleaseInfo`: version parsing, ordering, draft / prerelease / asset gates, API-order independence | ✅ **measured** — `tests/test_logic.py` executed 2026-11-19 and again 2026-12-04, 14/14 passing both times |
| **no expected-hash or signature comparison exists anywhere** | ✅ **measured by exhaustive grep** — every `sha256` site computes or reports; none compares |
| the candidate version rules: base selection, candidate tags not pushing the base forward, a prerelease manifest refused, a malformed minute refused | ✅ **measured** — `tests/test_rc_version.py` executed 2026-12-04, 9 passing, 1 skipped |
| **a candidate's bump commit is on no branch** | ✅ **measured** 2026-12-04 — `git branch -a --contains fd1859b` is empty |
| **a candidate's tag parent is the `main` tip it claims** | ✅ **measured** 2026-12-04 — `v1.1.1-rc.202611301345^` and `origin/main` are both `a64adaa` |
| **the shipped tree equals the gated tree apart from the manifest version** | ✅ **measured** 2026-12-04 — `git diff a64adaa fd1859b -- custom_components/companion_apk` is `manifest.json` only, and the two manifests are equal once `version` is removed |
| **the published asset's bytes match the digest in its own notes** | ✅ **measured** 2026-12-04 — the 62 748-byte asset was downloaded and hashed: `44fca699…aab14`, matching both the release body and the `digest` GitHub records for the asset |
| **the published asset holds exactly the tag's tracked component** | ✅ **measured** 2026-12-04 — all 16 entries compared byte-for-byte against `git show <tag>:<path>`; identical, and the manifest inside the zip carries the candidate's version |
| the three "nothing of the house" scans catch what they claim and do not trip on version strings | ✅ **measured** 2026-12-04 — the patterns were extracted from the workflow file and run against the 5 private addresses they must catch, the 5 version strings they must not, and the committed component: 14/14 |
| the archive allowlist equals the git-tracked component | ✅ **measured** 2026-12-04 — reproduced locally from `origin/main`'s tree, 16 files, exact match. The `zip -qr -X` invocation itself was **not** reproduced (no `zip` on this host); Python's `zipfile` was used, which the allowlist and scans read identically |
| GitHub release assets on this repository being replaceable in place | 🟡 **observed-only** — the API reports `"immutable": false` for the one candidate; **no replacement was attempted** |
| the branch guard refusing a `workflow_dispatch` from a feature branch | 🟡 **observed-only** — explicit in the `decide` job and asserted by `test_candidates_are_only_cut_from_main`, which was **not run**; no dispatch was attempted |
| the prune keeping the newest 10 and retaining tags | 🟡 **observed-only** — read from the step. Only one candidate has ever been published, so the prune has never had anything to delete |
| `decide` skipping a quiet night | 🟡 **observed-only** — read from the step; the `nothing-to-do` job has presumably run on most nights since 2026-11-30, but no run log was read |
| the publisher holding `contents: write` in `publish` alone, and `contents: read` at workflow level | 🟡 **observed-only** — read from the workflow at `a64adaa`; asserted by `test_publishing_is_the_only_job_that_can_write`, which was not run |
| every `git push` in the publisher targeting `refs/tags/` | 🟡 **observed-only** — read from the workflow, and corroborated by the measured fact that `main`'s tip is unchanged and the bump commit is on no branch |
| poll → select → download → index → HTTP endpoints, end to end | 🟡 **observed-only** — `tests/test_integration.py` asserts it against mocked hosts, but was **not executed in this run**; see the note below on what "mocked" excludes anyway |
| a truncated download is deleted and never served | 🟡 **observed-only** — `test_truncated_download_is_not_served`, not executed here |
| `require_auth` blocks an anonymous request | 🟡 **observed-only** — `test_require_auth_blocks_anonymous_requests`, not executed here |
| `index.json` survives a reload and drops entries whose file is gone | 🟡 **observed-only** — `test_index_survives_a_reload`, not executed here |
| purge honours `keep_versions` | 🟡 **observed-only** — `test_old_versions_are_purged`, not executed here |
| a flavor change selects a different asset | 🟡 **observed-only** — `test_minimal_flavor_downloads_the_minimal_asset`, not executed here |
| services are removed on unload | 🟡 **observed-only** — `test_unload_removes_services`, not executed here |
| the inlined install-page SVG matches `brand/icon.svg`, and the PNGs are where HA looks | 🟡 **observed-only** — `tests/test_brand_icon.py` imports `http_views`, so it needs Home Assistant too; not executed here |
| the served file is never re-hashed, so the published hash can diverge from the response body | 🟡 **observed-only** — read from `_apk_response` and `_resolve`; no test covers it and no swap was attempted |
| `/apk/{version}` ignoring the configured flavor | 🟡 **observed-only** — `store.get(version)` is called with no flavor argument |
| `index.json` `filename` not re-sanitised on load | 🟡 **observed-only** — reasoned from `MirroredApk.from_dict` plus `ApkStore.file_path`; **no traversal was attempted** |
| views outliving the config entry and answering `503` | 🟡 **observed-only** — the registration guard is explicit in the source; the tests cover service removal, not route lifetime |
| the token being sent to the API and withheld from the asset host | 🟡 **observed-only** — explicit in `coordinator.py` and `store.py`, with a comment; not observed on the wire |
| auto-download returning the pre-download snapshot | 🟡 **observed-only** — read from `_async_update_data`; no test asserts the intermediate state |
| fork PRs having nothing to reach | 🟡 **observed-only** for the facts (`pull_request`, zero `secrets.*`); ⚪ **inferred** for the platform semantics of that trigger |
| the real `api.github.com` responses, including rate-limit body text | ⚪ **inferred** — no live call was made in this run. The rate-limit branch matches the literal string `"rate limit"`, which is an assumption about GitHub's wording |
| the real redirect to `release-assets.githubusercontent.com` | ⚪ **inferred** — the tests use a fictional `objects.githubusercontent.test`; the real host is named only in `README.md` |
| upstream still publishing the five asset names in `FLAVOR_ASSETS` | ⚪ **inferred** — a hardcoded table, never checked against live upstream here |
| upstream signing the APK with the Home Assistant project key | ⚪ **inferred** — happens in `home-assistant/android`; nothing in this repo observes or verifies it |
| Android rejecting a cross-key replace, and enforcing `versionCode` monotonicity | ⚪ **inferred** — Android platform behaviour as documented in `README.md` and `docs/tablet-setup.md`; not reproduced |
| a GitHub release asset being replaceable in place | ⚪ **inferred** — GitHub platform behaviour, not tested |
| the effective scope of `validate.yml`'s `GITHUB_TOKEN` on its own triggers | ⚪ **never probed** — still no `permissions:` block in that file, so it is the repository/organisation default, which is a GitHub setting and not visible from the repository. `release-candidate.yml` declares its own and is not affected |
| the `gates` job inheriting the caller's `contents: read` rather than the repository default | ⚪ **inferred** — GitHub's reusable-workflow permission semantics. Nothing in this repository states it and no run was inspected |
| `gates` and `publish` running on separate ephemeral runners, so a gate action cannot reach the published bytes | ⚪ **inferred** — GitHub Actions job isolation. This is the claim §5.3 leans on hardest and it is platform behaviour, not something this repository demonstrates |
| a locally-called reusable workflow running at the caller's commit | ⚪ **inferred** — asserted in the workflow's own comments and relied on by §3b; it is GitHub platform behaviour, not observed here |
| **whether the gates were actually green for the published candidate** | ⚪ **never probed** — the workflow run's logs and conclusions were not read. The candidate's existence implies the `publish` job ran, which implies `needs: gates` was satisfied, but that is a deduction from the workflow file and not a reading of the run |
| candidates sorting above the stable release and below the release they are candidates for, under HACS's `AwesomeVersion` | ⚪ **inferred** — `test_candidates_sort_above_the_stable_release_they_follow` exists and **was skipped**: `awesomeversion` is not installed here. The ordering claim in `rc_version.py`'s docstring is therefore unverified in this run |
| the HACS per-repository "Show beta versions" opt-in, and prereleases being hidden without it | ⚪ **inferred** — HACS behaviour, described in `docs/releases.md` and the generated notes; no controller was touched |
| which commit HACS actually serves a user | ⚪ **inferred** — tag-vs-branch resolution is HACS's behaviour, not this repo's. What *is* measured is that an `rc.*` tag points at a commit on no branch, so on the beta channel this cannot be any commit on `main` |
| anything about a real tablet, or whether any device ever installed a mirrored APK | ⚪ **never probed** — no device was contacted |
| whether any controller has ever installed a candidate | ⚪ **never probed** — the asset's public download count is not evidence about a controller, and no Home Assistant instance was contacted |

**What "mocked" excludes.** Every network edge in the integration test suite is
served by Home Assistant's `AiohttpClientMocker`. So even a green CI run only
covers the integration's own logic, gates and HTTP surface, and says **nothing**
about GitHub's real responses, the real redirect chain, TLS behaviour, real
asset sizes, or rate limiting. The two substitution points that matter most —
the LAN hop and the mirror directory — are not exercised by any test at all.

**Worth closing if this diagram is ever used for change planning.** Six
read-only checks, in rough order of value:

1. The repository's Actions **token-permission setting** — the one thing §5.1
   cannot determine from the repository, and it decides what a mutable gate
   action gets handed.
2. Whether **GitHub's immutable releases** are available on this repository.
   Turning them on would close §3b.2 #1 and #4 outright, which is the only
   structural fix available on that path short of signing.
3. The **run logs of the published candidate**, to turn "the gates must have
   been green" from a deduction into an observation.
4. Whether upstream publishes any **checksum or attestation asset** the mirror
   could actually verify against (`const.py` knows only the APKs and
   `version_code.txt`).
5. One live call to `api.github.com` to confirm the **rate-limit body wording**
   the coordinator matches on.
6. `awesomeversion` installed once, to run the one skipped test and settle the
   **candidate ordering** claim HACS depends on.

Two of these — 1 and 2 — are repository *settings* rather than code, which is
exactly why they have survived three revisions of this document unprobed.

---

## 9. Read next

- `README.md` — the user-facing feature set, the signing-key warning, and the
  security rationale for unauthenticated endpoints
- `docs/releases.md` — the prose counterpart of §3b: the two channels, what a
  candidate is, how to opt one controller in, and why `main` is never written to
- `docs/tablet-setup.md` — the consumer end of §3: tap, ADB, automated ADB,
  rollback, and the per-flavor table
- `.github/workflows/release-candidate.yml` — §3b in 498 lines, most of them the
  reasoning behind a gate rather than the gate itself
- `scripts/rc_version.py` — the candidate ordering rule, and why the base moves
  when it does
- `custom_components/companion_apk/const.py` — every upstream name, URL and
  limit in §3, in one file
- `custom_components/companion_apk/store.py` — §3.1 and §3.2 in 345 lines
- `tests/test_logic.py` — the gates in §3 as executable assertions, runnable
  with no Home Assistant installed
- `brand/README.md` — the build-time icon path and why the PNGs live inside the
  component
