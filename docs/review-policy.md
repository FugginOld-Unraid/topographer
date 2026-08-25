# Review policy

Agent tools get pointed at this repo and they disagree, because they govern
different layers. This file exists so a finding is accepted or rejected on
policy rather than re-argued each session.

Most of what looks redundant here is a place where the simpler version shipped
and was wrong. A tool whose premise is "take the lowest rung that works" will
propose re-introducing several of them, fluently. Every entry below carries the
commit that paid for it.

Arbitration order lives in global CLAUDE.md and is not restated. Repo
operational rules — pipeline, commands, tests, the gotchas — live in
[CONTRIBUTING.md](../CONTRIBUTING.md); vocabulary in [CONTEXT.md](../CONTEXT.md).

## Scope

**Superpowers** — process, all code. TDD here means the repo's own idiom: an
`assert`-based `__main__` self-check in the module, or a small `tests/test_*.py`,
registered in *both* `.github/workflows/ci.yml` and CONTRIBUTING → Tests. A plan
does not outrank a self-check. There is no `docs/superpowers/` directory to hang
one off. Work lands on `dev`, which CI runs; `main` is a publishing branch
(CONTRIBUTING gotcha 9) and merging to it is a release.

**Ponytail** — `/ponytail-review` on a diff only, scoped to presentation and
packaging: `renderers/html/index.html` markup and styling, docs, workflow files.
Do **not** run `/ponytail-audit` against this tree. Global CLAUDE.md already
forbids it for repos with layered validation or a mutating hardware/filesystem
path; this repo has both. The layering is deliberate and each layer catches what
the previous cannot — `guarded_path` is basename, then charset allowlist, then
realpath containment; the widget secret protocol is mask-out, then whitelist-in,
then inherit; the widget network path is SSRF guard, then transport. Adjudicating
those false positives costs more than the true positives are worth.

Excluded from YAGNI review entirely, reviewed for correctness and never for
style: `install.sh`, `uninstall.sh`, `update.sh`, `bootstrap.sh`,
`bootstrap.ps1`, `agent/`, and `renderers/html/agent_bundle.py`. These edit an
Unraid flash `go` script, install packages, and unpack a bundle onto machines
that are not git checkouts.

**ui-ux-pro-max** — `--domain ux` and `--domain icons` only, as a checklist to
read the code against. Never `--design-system`, never `--persist`. The dashboard
is one self-contained `index.html` with an inline `<script>` block and no build
step, served from disk per request. A finding that proposes a framework, a
bundler, a CSS utility library, or a new runtime dependency is out of scope by
construction — `requirements.txt` is intentionally tiny.

## Rejected on sight

A proposal to delete, collapse, or "simplify away" any of the following is a
defect in the review.

**Identity and the pipeline.**
`core/identity.py` as the single owner of link-endpoint resolution — `node_id`,
`build_index`, `resolve_links` (`238f737`). Collectors address endpoints by
whatever identifier their source holds and `normalize` folds duplicate nodes
away; both mismatches silently deleted every Proxmox guest nesting link, every
Docker one, and every SNMP switch-port edge. Its ambiguity rule is part of the
fix: a name two nodes answer to resolves to **neither**, and a real id outranks
an alias. Guessing is not a simpler equivalent.

`run_collectors()` being a function with every source inside its guard, and
`source`/`last_seen` stamped centrally (`f774f62`). `zones()` outside the guard
meant an `opnsense` block with `enabled: true` and no api key raised `KeyError`
and killed the whole scan; `pingsweep` never calls `_tag()`, so its nodes landed
`source="unknown"` with no `last_seen` and skewed `enrich`'s offline aging.

`card.project()` at `/api/ingest`, and its keeping of falsy-but-real values
(`cap=0`, `up=False`, `fill=0.0`) (`79d8e61`). Ingest is the one place foreign
cards enter from every remote agent and every SSH-scanned host; it previously
checked `isinstance(dict)` and nothing else. The falsy trap is the one
`card.py`'s module docstring warns about (`card.py:10`).

`scanners/make_linux_topo.py` importing nothing from this repo (gotcha 2, comment
at `:497`). `scan_host` pipes that file *alone* over SSH to machines without the
repo. It is a Card by convention, not by import, and that is the deliberate
exception.

Collectors staying stdlib-only, returning `[]` on any failure and never raising
(gotcha 3).

**Security barriers.**
`renderers/html/_guard.py::guarded_path` as the single path-injection check, with
both stores as one-line callers (`589f0b9`). The same barrier was copy-pasted
into `store.py` and `widget_store.py`, each with its own self-check testing the
same vectors, so a fix to one silently skipped the other. Do not re-inline it,
and do not drop any of its three stages.

`widget_store.py:52` refusing a non-basename host rather than basename-reducing
it — see the comment at `store.py:56`.

Snapshot restore accepting an id only when it already equals its own
`stable_slug` (`37c0753`). Severing the taint is the fix, not the guard: without
it `"../../escape"` was reshaped into a bogus `"escape"` card rather than refused.
`guarded_path` still contains it, but a custom guard is invisible to CodeQL —
that is two layers on purpose.

`/api/export?id=` resolved against `store.ids()` before it reaches
`Content-Disposition`, with `quote()` kept as the second layer (`879b12e`,
`2293c7b`). The 404 on an unknown id is part of the fix — it previously returned
200 with a bundle of `{"error": ...}` stubs.

`widgets/fetchers.py::_guarded` calling `net.allowed()` before **every**
collector-backed fetch, `proxmox` and `unifi` both (`238f737`). `_effective_config`
layers the `config.yaml` token under a user-supplied widget url, so a widget
pointed at a public host was handed the real API token every 20s. `unifi()` did
not even fail closed — it returned a populated stats dict. `collectors/transport.py`
is documented as NOT SSRF-guarded on purpose; the guard belongs at the widget
boundary, not there.

`widgets/policy.py::clean()` applied on snapshot restore, and unknown types
skipped rather than stored (`238f737`). An unknown type declares no secret
fields, so `/api/widgets` echoed the whole stored config to the browser.

`renderers/html/report.py`'s escaping self-check (`f774f62`) — the invariant
gotcha 6 rests on. A device label of `</script><img src=x onerror=alert(1)>`
must neither reach the document as markup nor close the `<script>` holding the
raw payload. The dashboard's SVG builder using `textContent` for scanned or
host-supplied strings is the same rule at the other end.

`tests/test_pipeline.py`'s `__main__` walking every `test_*` in the module rather
than listing them by name (`238f737`). The named list meant a new test silently
never ran.

**Measurement and units.**
The unified cap vocabulary, and `iface` being set on Windows (`8b2effa`). GPU cap
was 4 on Windows and 8 on Linux; a 10G NIC was cap 20 on Windows against a Linux
scanner storing real link speed in Gb/s, so every X710's utilisation bar read
half the true percentage.

`perf_iface()` taking the **raw** adapter description, never the cleaned label
(`8b2effa`, guard at `make_pc_topo.py:382`). `clean()` strips `(R)` while the perf
counter keeps it as `[r]`; the first version matched 2 of 6 adapters. The mapping
was measured against live `\Network Interface(*)` instance names, not derived.

The `_fresh(key, ttl, compute)` memo **not** being folded into `PushCache`
(`79d8e61`) — this was proposed in review and rejected with a reason. `PushCache`
keeps a pushed sample and tags it live/stale; `_fresh` recomputes on expiry.
Reusing it would serve stale data.

The `config.yaml` and `catalog.json` mtime caches honouring a live edit
(`79d8e61`) — verified by editing on disk and watching the row count follow.

**Deployment reality.** Each of these is a wrong instruction that costs a
debugging round-trip on the production setup.

No `systemctl` on Unraid — it is Slackware and the dashboard runs as a container:
`docker restart topographer` (gotcha 7, `a094297`). `install.sh` refuses on
Unraid; `uninstall.sh`'s Unraid removal path is **not** dead code — without it a
retired native install kept relaunching `topo_server.py` from the boot `go`
script and fought the container for port 8770. `tests/test_uninstall_unraid.sh`
and its `TOPO_BOOT` override guard that `sed`.

The flash launcher and `report.sh` invoked via `bash`, plus the go-hook self-heal
(`af2f561`). `/boot` is FAT: `chmod +x` is a no-op and direct exec fails with
Permission denied.

Never `git pull` on a reporting client (gotcha 8). It runs the extracted agent
bundle, not a checkout. Ship agent-side code by updating and restarting the
dashboard **server** (it builds the bundle from `AGENT_PATHS`), then re-running
the bootstrap on the client.

Glances detected with `importlib.find_spec` and launched via `python -m`, never
`which glances` (`2063557`); `python3-pip` installed at provision time and agent
stdout line-buffered (`0468994`). The console script isn't on PATH under
systemd/cron/non-login shells, so `ensure()` bailed silently and no remote Linux
host ever showed a panel.

`.ps1` files ASCII-only, and PowerShell named params bound with a hashtable splat
(gotcha 4, `b32cac9`). An array splat bound positionally: `report.ps1` got
`Server='-Install'` and ran in reporting mode with a broken `--server`.

The CA template icon URL pinned to commit `b439bc1`, not `/main/` (`bb2e5f5`).
A mutable raw URL 404s every cached CA entry when the artwork moves. Re-pin only
if the artwork itself is replaced.

`config.yaml` never committed; placeholders only in `config.example.yaml`
(gotcha 1).

## Do not re-add

Code removed for a reason, which a reviewer would otherwise propose as a
hardening or a feature.

- **The Proxmox nodes→guests tree inside the widget** — `0d8b8c7` reverted
  `da52d2e`. A widget is a service summary, not a dashboard; that view lives on
  the PVE host's dashboard.
- **`CLAUDE.md` in this repo, root or per-module** — `f4027dc` reverted `f3809a7`,
  which had added a root file plus one per module. The root file that survived
  that revert has since been removed too: the global `~/.claude/CLAUDE.md` is the
  only source of agent instructions, and CONTRIBUTING carries everything
  repo-specific.
- **The native Unraid install path in `install.sh`** — retired in `a094297`. The
  container is the supported install there.
- **Required `url`/`token` fields on the proxmox/unifi widget forms** — removed in
  `e8bf54b`; a blank form inherits the `config.yaml` collector block.
- **File-based widget icons (`wicons/<name>.svg`)** — those files do not exist;
  `a050175` shipped them and every widget fell back to a monogram until `22583f8`
  restored the `/icon` proxy. Monogram is the fallback, not the source.
- ~~**A per-load skin auto-save**~~ — `165fd64` added a one-time migration flag
  because an auto-save on every load masked a changed default in returning
  browsers. **Superseded by `72dec79`**, which dropped the named skins for
  dark/light following the OS. There is no migration flag and no Unraid Dark
  now, and `index.html` writes the preference on every `setTheme` by design —
  it stores `''` for auto, so there is no default left to mask. Kept as the
  record of why a stored skin value is a trap, not as a live prohibition.

## Documented boundaries

Read the comment or the commit before proposing a change here. Not a hard
prohibition.

- **The duplicated tree assembly across the two scanners** — `8b2effa` looked at
  it and decided it stays: the damage was semantic divergence between the two,
  not the duplicated lines. Unify the *vocabulary*, not the code.
- **`collectors/transport.py` deliberately not SSRF-guarded** — collector urls
  come from admin `config.yaml`. Adding a guard there is not the fix for a widget
  problem; see `_guarded`.
- **Card's optional animation fields** (`cap, grp, up, fill, link, iface`) —
  optional by design, and `make_linux_topo.py` reproduces the contract inline.
- **Sidebar-row shaping staying in `topo_server`, not `store.py`** — it needs
  `server_ip`; the store is bytes in/out with nothing server-specific
  (`589f0b9`).
- **`unifi_snmp`'s `id_hint`** — still emitted (`unifi_snmp.py:91`) and carried in
  the SNMP fixture (`tests/test_pipeline.py:78`), though nothing reads it:
  `core/identity.py` made it redundant, and `238f737` says *makes redundant*
  rather than removing it. Deleting it is a defensible finding, but check
  `build_index` first — the alias table is what replaced it, and the fixture
  exercises that path with the hint present, so a green test after removing it
  proves less than it looks.
- **The Widget Store is server-side only**, and is not in the agent bundle.
  Glances is **not** the same case: `core/glances.py` ships in `AGENT_PATHS`
  (`agent_bundle.py:24`) so remote hosts run it and push. Only the *panel* is
  server-side. CONTRIBUTING said "both server-side only" until this was caught;
  read `AGENT_PATHS` rather than any prose.
- **`renderers/html/index.html` is served from disk per request** — HTML/CSS/JS
  edits need a hard refresh, not a restart (gotcha 5). Caching it is a change to
  the dev loop, not an optimisation.

## Not evidence

Deliberately excluded, so the next pass does not re-harvest them as protections:

- **`2293c7b`** — percent-encoding the download filename. Its own message says
  "the regex scrub was already safe"; it exists to be legible to CodeQL. The
  layer stays, but nothing failed in the field. `879b12e` is the evidenced one.
- **Layout, copy, and rebrand commits** (`7b6e0eb`, `18f188f`, `dca3674`,
  `5b21092`) — preference, not scar tissue.
- **Line-count reductions** (`topo_server.py` 945 → 754 across `f774f62` and
  `79d8e61`) — an outcome of two reviews, not a standing mandate to keep
  shrinking. A guard is not surplus lines.
- **Anything inferred from code shape** with no commit and no comment behind it.

## Cadence and disposal

Review on trigger, not on a calendar: a change under `core/identity.py`,
`core/normalize.py`, `renderers/html/_guard.py`, `widgets/policy.py` or
`widgets/net.py`; a new collector or widget Type; a change to any install,
uninstall, update or bootstrap script; a change to the agent bundle's
`AGENT_PATHS`; and each tagged release.

Findings become issues or are rejected in the same session. **Review reports are
never committed** — a retained one is re-read as context by the next pass and its
contents re-reported.

Known gap, now closed: gotcha 2's self-containment check was documented as a grep
but ran nowhere. `tests/test_review_policy.py` runs it, alongside the
mechanically checkable seams named above, and is registered in CI. It pins names
and wiring only — the prose is not testable and is not tested.
