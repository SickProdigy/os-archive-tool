# Debian deployment and operations

The monthly OS / weekly tools updater is deployed from this existing shared checkout on the Debian Docker engine. This is an operations guide, not a pending Windows-to-Debian handoff. The configured set contains **91 automatic targets and 20 manual entries**; see [README.md](README.md) for release-series/retention behavior and [CATALOG.md](CATALOG.md) for exact selections.

## Paths and identity

| Setting | Debian value |
| --- | --- |
| Repository | `/srv/samba/media/Documents/prodigy/Coding-Programming/Repos/os-archive-tool` |
| Archive bind source | `/srv/samba/media/Documents/prodigy/Coding-Programming/Operating-Systems` |
| Container archive path | `/archive` |
| Archive owner/runtime user | UID `1000`, GID `1006`; verify again before changing identity |
| Compose service | `updater` |
| Default container name | `os-archive-tool-updater-1` |

These are server-local files exported to Windows as `S:\Documents\prodigy\Coding-Programming\...`. An agent container may see the same repository under `/media/prodigy/Coding-Programming/Repos/os-archive-tool`; Docker bind sources must still use the daemon-host path above. A path containing `samba` does not imply a remote CIFS mount. Do not clone, copy, or pull just to transfer edits from Windows.

Use the existing `.env`. Create it from `.env.example` only when absent, and preserve owner-managed settings. The deployment uses an absolute `OS_ARCHIVE_DIR` and numeric `PUID`/`PGID`. Never use workstation-specific paths on Debian.

## Inspect before changing anything

From the existing repository on Debian:

```sh
pwd
git status --short --branch
git log -1 --oneline
docker info --format '{{.Name}} {{.OperatingSystem}}'
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 updater
stat -c '%u:%g %a %n' /srv/samba/media/Documents/prodigy/Coding-Programming/Operating-Systems
df -h /srv/samba/media/Documents/prodigy/Coding-Programming/Operating-Systems
```

Preserve unrelated working-tree changes and keep the primary checkout on `main`. When using an agent container that cannot resolve the daemon-host path locally, inspect ownership/free space through the service's `/archive` mount instead. Do not create a replacement archive directory to work around a path mismatch.

The initial set downloads many tens of GB. Confirm adequate free space and write access as the configured numeric user; do not recursively change archive ownership as a shortcut.

## First launch or image update

```sh
# First launch only; never overwrite an existing .env.
if [ ! -e .env ]; then cp .env.example .env; fi
# Verify archive path and numeric owner IDs in .env before proceeding.
docker compose config --quiet
docker compose build updater
docker compose run --rm updater check
docker compose up -d updater
docker compose logs -f --tail=100 updater
```

Investigate automatic-provider errors before treating the set as accepted. Never bypass checksum verification. Manual entries are expected and do not fail a check.

After code/catalog changes, use `docker compose up -d --build updater`. A commit/push publishes history but does not deliver files to this shared checkout; rebuilding makes source changes available to the Debian container. `.env`/Compose changes need `docker compose up -d updater`. Documentation changes do not require a restart.

Prefer applying image updates after a download completes, because interrupted transfers restart from zero. Keep no more than one archive writer. The archive is already organized: **do not rerun migration or reorganize it during deployment**.

## Existing qBittorrent integration

The deployment enables `compose.qbittorrent.yaml` through `.env` to reach the existing `qbittorrent:8089` API on `homelab`. The dedicated category is `os-archive`, with tag `os-archive-tool` and save root `/downloads/qbit/os-archive`. This maps to `/srv/samba/media/unsorted/qbit/os-archive` on Debian and read-only `/torrent-staging` in the updater. No qBittorrent container restart or global preference change is required.

The category/save directory is separate from manually managed torrents. The updater can reuse only torrents matching its ownership markers and per-infohash path. If an existing category or torrent conflicts, it fails visibly instead of changing that entry. Publisher torrent metadata and SHA256 remain mandatory; only fully completed exact-name payloads are copied into the archive, then independently hashed before publication. Staging/seeding data is retained.

See [README.md](README.md#optional-qbittorrent-handoff) for configuration and optional API authentication. The existing API access rules must allow the updater's private-network address. Do not disable authentication globally to enable this integration. Use the `os-archive` category in qBittorrent to inspect peer activity and remaining bytes. A lack of peers can delay the transfer even when torrent metadata and API access pass checks. After the five-minute wait, the report records `pending` and continues the remaining catalog; the month marker remains incomplete until a later pass verifies the finished torrent.

## Independent OS selections

The current catalog prioritizes full MediCat bundle verification and newly added boot tools (Super Grub2 Disk, Rescatux and Grml), followed by independent OS additions, ahead of rechecking the larger existing set. There are 16 weekly automatic tool targets. A catalog row is a media selection; architecture, format and release variants do not count as additional OS products. See the README variety table and generated catalog family list.

Haiku/ReactOS are explicitly marked beta/alpha in the catalog, reports and per-target pointers. EDR-DOS selects a bootable image release asset, not kernel-only ZIPs. Haiku checksums come from its official milestone page; OpenIndiana's advertised image path is mapped unchanged to its publisher-listed Princeton mirror after the primary download host returned HTTP 403. Original ISO/ZIP formats are retained.

## Schedule and completion

The daemon checks `.os-archive-month` when it starts. If that UTC month is incomplete, it runs the full selected catalog immediately, including tools. After a successful month, it runs targets with `cadence: "weekly"` when `.os-archive-tools-week` differs from the current UTC ISO calendar week. A successful full pass satisfies both periods; it does not launch a duplicate tools pass that day.

The daemon sleeps 24 hours after each scheduling decision/pass. Failed or pending passes retry daily. A failed weekly tools pass leaves a successful OS month intact. There is no fixed date/time timer, second writer, additional cron entry, or separate tools container.

`restart: unless-stopped` handles Docker/server restarts. The daemon holds `.os-archive.lock` throughout its lifetime, including sleep. Never delete that lock file to work around another writer.

Use three kinds of evidence:

- **Progress:** Docker logs and growing `.part` files. Existing files may be hashed for reuse before a new download starts.
- **Per-target completion:** verified media plus the target's `latest.json`, `latest-12.json`, or `latest-previous-lts.json` pointer.
- **Full selected pass:** `update-report.json`, written only when the entire pass finishes, and `.os-archive-month`, updated only if every selected automatic target succeeds.
- **Tools-only pass:** `tools-update-report.json` and `.os-archive-tools-week`; the weekly report never replaces the full report. Full passes record tool results in the full report instead.

An older report can remain visible during a new pass. A subset sync replaces the report with that subset; its results are not proof of full-catalog completion. Manual rows are informational. A running container is not a successful-download or boot-acceptance check.

Inspect persisted state without changing it:

```sh
docker compose exec -T updater python -c 'import collections,json,pathlib; p=pathlib.Path("/archive/update-report.json"); print(collections.Counter(r["status"] for r in json.loads(p.read_text())) if p.exists() else "No completed-pass report yet")'
docker compose exec -T updater python -c 'from pathlib import Path; p=Path("/archive/.os-archive-month"); print(p.read_text() if p.exists() else "No successful monthly marker")'
docker compose logs --tail=100 updater
```

## One-shot runs and changed selections

Stop the daemon before a one-shot writer run, then restart it:

```sh
docker compose stop updater
docker compose run --rm updater sync
docker compose start updater
```

A one-shot sync does not set either scheduling marker. Use `check --tools` or `sync --tools` for the weekly selection; the latter writes only the tools report. `check` is read-only metadata discovery and can run alongside the daemon. Use `--only <id> ...` for focused checks, but remember that a subset sync replaces the whole report.

The scheduling markers are not tied to a catalog checksum. If the catalog or a `--only` override changes after that month completed, restarting alone will not trigger a new pass. To explicitly force the rebuilt daemon to run again:

```sh
docker compose stop updater
docker compose run --rm --entrypoint python updater -c 'from pathlib import Path; [Path("/archive", name).unlink(missing_ok=True) for name in (".os-archive-month", ".os-archive-tools-week")]'
docker compose up -d --build updater
```

This removes only the two scheduling markers. Verified files are retained and reused. Existing manual files, older automatic versions, and archive organization journals are not deleted.

## Troubleshooting

| Symptom | Check/action |
| --- | --- |
| Permission denied | Compare numeric PUID/PGID with archive ownership and actual `/archive` write access; the host CLI user's identity alone does not prove container access. |
| Missing/stale source changes | Confirm the shared source and the engine in use, then rebuild the image on Debian. Do not pull merely to transfer shared edits. |
| Writer-lock error | Check the running service; stop the daemon before one-shot sync. Keep the lock file. |
| Provider/checksum error | Read the error row, run `check --only <id>`, and investigate official metadata/mirror changes. Do not accept an unverified file. |
| Slow start with no file growth | The updater may be hashing existing media; inspect logs and open files before assuming it is stalled. |
| Low disk space | Known-size downloads require their size plus 512 MiB. Historical/manual files and superseded downloads are retained. No automatic cleanup exists. |
| Old report or missing marker | A pass may still be running, a target may have failed, or the report may describe a subset. Check logs and per-target pointers. |
| Partial file after interruption | Partial bytes can remain after abrupt termination. The next attempt restarts from zero; do not publish a `.part` file as verified media. |

Local audit evidence, metadata checks, and validation output may be retained in ignored `test-output/`. Move plans, inventories, verification records, and preserved invalid historical downloads live under the archive's `.organization` directory. Quarantine is an explicit audit action, not an automatic updater feature. None of these local records belong in Git.

MediCat full-bundle checks now run weekly using the official release table and the historical publisher SHA256 for v21.12. Future published bundles without matching strong checksum metadata fail visibly and retain the old bundle; empty future placeholders are ignored. The listed HTTPS mirror may return 403 for missing downloads. Existing bundles are verified without redownloading, and all historical toolkits remain untouched. No individual-tool patching or USB preparation is performed.
