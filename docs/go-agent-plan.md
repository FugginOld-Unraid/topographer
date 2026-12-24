# Topographer: plan to move the reporting agent to Go

**Status:** planned, not started. Written 2026-12-23 against `main` at `4321f74`.
**Scope:** the reporting agent only. The dashboard server, collectors, network pipeline and widgets stay in Python.

## Summary

The agent runs on every machine Topographer watches, which makes it the part where Python costs the most. Today a new client may need Python, pip, Glances and several system packages installed first. One Go binary can replace the Python, pip and Glances parts.

- **Size of the job:** 1,601 lines of Python across six files, plus the four shell and PowerShell scripts that install and launch them.
- **Server impact:** small. The agent keeps posting the same JSON to the same four endpoints, so old and new agents can run side by side.
- **Biggest win:** Glances is no longer installed or launched on clients.
- **Biggest unknown:** Windows telemetry.

## What the agent is today

| File | Lines | Job |
| --- | ---: | --- |
| `scanners/make_linux_topo.py` | 571 | Linux hardware tree |
| `scanners/make_pc_topo.py` | 403 | Windows hardware tree, through PowerShell |
| `core/glances.py` | 228 | Install, launch and read Glances |
| `agent/topo_agent.py` | 175 | Scan, post and loop |
| `core/local_telemetry.py` | 117 | CPU, temperature, network and disk sample |
| `scanners/scan_services.py` | 107 | Containers and running services |

`report.sh`, `report.ps1`, `bootstrap.sh` and `bootstrap.ps1` install and start it.

## Why Go helps here

- **No runtime to install.** `bootstrap.ps1` currently installs Python with winget, then asks the user to open a new window and run the command again.
- **No Glances on clients.** The agent tries pip, `ensurepip`, `--user` and `--break-system-packages`, then starts a separate web server that outlives it. A native reader needs none of that and opens no port.
- **No hidden-window workaround.** The Windows installer hunts for `pythonw` and falls back to a VBScript launcher. A Go binary built with `-H=windowsgui` opens no window.
- **One file to update.** Clients download a single binary instead of a file bundle.

`pciutils`, `util-linux` and `dmidecode` are still used in the first version. Replacing them is not part of this plan.

## Contract: what must not change

| Endpoint | When | Body |
| --- | --- | --- |
| `POST /api/ingest` | Start, then every 300 s | `{name, generated, nodes[]}`; the reply's `id` is used for every later call |
| `POST /api/telemetry` | Every 3 s | `{host, cpu, cpu_temp, net_gbps, disk_mbps, nics{}}` |
| `POST /api/ingest-services` | Start, then with each scan | `{host, engine, containers[], services[]}` |
| `POST /api/ingest-glances` | Every 3 s | `{host, cpu, cpu_name, mem, system, net, diskio, temp, procs[]}` |

- The optional shared token goes in the `X-Token` header.
- Nodes follow the Card contract in `renderers/card.py`. Unset fields are left out, but real falsy values (`up: false`, `cap: 0`, `fill: 0.0`) must be sent. In Go that means pointer fields with `omitempty`.
- Node ids stay `n0`, `n1`, … in the same order.
- `iface` on Windows must match the performance-counter name built from the **raw** adapter description, as `perf_iface()` does.
- `cap` and `grp` values must agree between the Linux and Windows scanners.
- The `ingest-glances` name stays even though Glances is gone, so the server needs no change.

## Target layout

Module path: `github.com/FugginOld-Unraid/topographer`.

```
cmd/topo-agent/        run, once, scan --stdout, install, uninstall, version
internal/card/         Card type and JSON rules
internal/hwscan/       Linux and Windows hardware trees
internal/telemetry/    fast sample
internal/hostmetrics/  the six panels Glances supplied
internal/services/     docker, podman, systemd
internal/push/         HTTP client, token, retry
```

Don't put Go source under `agent/`: `AGENT_PATHS` ships that whole folder to clients.

**Builds:** Linux amd64, arm64 and armv7, plus Windows amd64. Unraid-pqcheck's Go helper came out at 6.0–6.7 MB for those four targets, so expect roughly 25 MB added to the server image.

## Getting the binary to clients

1. The Dockerfile gains a Go build stage and places the four binaries in `agent-dist/`.
2. The server adds `GET /agent/<os>-<arch>`. `/agent.tar.gz` and `/agent.zip` stay until Python agents are gone.
3. `bootstrap.sh` picks the build from `uname -m`; `bootstrap.ps1` downloads the Windows one.
4. Non-Docker servers update from a source tarball, which has no binaries. `update.sh` must download them from the matching GitHub release and check their SHA-256.

**Unraid:** files on `/boot` can't be executed. Bootstrap falls back to `/boot/config/topographer` when the array is down, which works for Python only because the interpreter reads the script. The launcher must copy the binary to `/usr/local/bin` before starting it.

**Trust:** clients download over plain HTTP from the dashboard today, and this plan keeps that. A checksum from the same server wouldn't protect against someone altering the traffic. Pinned HTTPS is worth its own issue.

## The SSH scan exception

`scan_host()` pipes `make_linux_topo.py` alone over SSH to machines with no agent. The server also runs the scanner and telemetry modules for its own machine. So those Python files can't be deleted when the agent moves.

**Plan:** keep them through Phase 5, with a CI test that runs both scanners on the same fixtures and fails if they differ. Then choose:

- **Retire Python:** the server detects the target's architecture and sends the Go binary over SSH; or
- **Keep both**, with the CI comparison as the guard.

## Existing gap to fix on the way

`bootstrap.sh` doesn't pass `TOPO_TOKEN` to the systemd unit or the Unraid launcher it writes. If the server has a token set, those agents are refused with a 403 after install. The same applies to the Windows task. The Go installer should save the token in a file only its user can read, never on the command line. This is worth fixing in Python now, without waiting for the port.

## What to take from Unraid-pqcheck

| From pqcheck | Use here? |
| --- | --- |
| `cmd/` and `internal/` layout | Yes |
| Static, trimmed, version-stamped builds | Yes |
| `.goreleaser.yaml` for several platforms and checksums | Yes; it already covers Linux and Windows |
| `go vet`, `gofmt`, `go test -race` in CI | Yes, as a new job |
| `release.sh verify` | Yes, for release binaries |
| `.plg`, `.txz` and PHP pages | **No.** Topographer ships as a container |

## Phases

| Phase | Work | Done when | Size |
| --- | --- | --- | --- |
| **0. Fixtures** | Record sysfs, `lspci`, `lsblk`, `dmidecode` and PowerShell output from Golem, a Pi 5, a Pi 3B and a Windows PC. Save the Python output for each | Four fixture sets with addresses, serials and hostnames removed | S |
| **1. Linux agent** | `card`, `push`, `hwscan` (Linux), `telemetry`, `services` | Same JSON as Python on every Linux fixture | L |
| **2. Replace Glances** | `hostmetrics` from `/proc` and `hwmon` | All six panels fill on Golem and a Pi with no Glances running | M |
| **3. Delivery** | Docker build stage, server route, `bootstrap.sh`, systemd and Unraid launchers, release assets | A fresh Pi and Unraid server report after one command, and after a reboot | M |
| **4. Windows** | `hwscan` (keep the PowerShell probe), native telemetry, scheduled task | Same tree as Python on the recorded PC, live rates, no window | L |
| **5. Move the fleet** | Re-run bootstrap one machine at a time, starting with one Pi | Every host on Go for two weeks | S |
| **6. Clean up** | Decide the SSH exception; remove the Python agent, bundle and Glances installer | No client depends on Python for Topographer | S |

Phases 1–3 are useful alone. If Windows proves expensive, stop there and keep Python on Windows.

## Traps

- **Rounding.** Python's `round()` rounds halves to even. Use `math.RoundToEven`, or fixture comparisons will drift.
- **Memory "used".** Glances and `/proc/meminfo` define it differently. Use total minus available, and expect the number to shift slightly.
- **Process CPU.** It needs two samples, and 100% means one full core. Keep that meaning.
- **Glances left running.** The old agent starts Glances detached, so it survives the upgrade. The new installer should report it, and stop it only if the old agent started it. Someone may use Glances for other things.
- **Root.** `dmidecode` needs root for memory details. Keep today's fallback to total memory.
- **Unsigned Windows binary.** SmartScreen or antivirus may flag it. Test on a normal PC before moving the fleet.

## Repo rules this touches

- **`main` publishes.** Each push to `main` rebuilds the public image, so do the work on `dev`.
- **Two lists stay in sync:** the test list in `CONTRIBUTING.md` and `.github/workflows/ci.yml`.
- **`.ps1` files stay ASCII.**
- **`docs/review-policy.md`** (on `dev`) protects `agent/` and the bootstrap scripts. Update its entries in the same commit as the change.
- Clients are never git checkouts. Update the server first, then re-run bootstrap on the client.

## Before starting

1. Is a slightly larger server image acceptable?
2. Is the Windows agent in scope, or Linux only at first?
3. Fix the token gap in Python now? Recommended.
