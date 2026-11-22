# Debian agent handoff

The user selected **monthly on Debian** and deferred server launch to their Debian agent. Source preparation and small live download tests were done from Windows; no Debian service has been launched.

## Existing paths

Use the existing server-local checkout:

```sh
cd /srv/samba/media/Documents/prodigy/Coding-Programming/Repos/os-archive-tool
```

This path follows the known shared `Repos` mount. Verify it with `pwd` before running commands. The intended archive is the sibling `../../Operating-Systems`, the same directory accessed as `S:\Documents\prodigy\Coding-Programming\Operating-Systems` on Windows. Do not clone another copy or pull merely to transfer the prepared files.

## Launch and verify

1. Read `README.md` and `CATALOG.md`, confirm archive permissions/free space and available Docker Compose access. The first complete run may download many tens of GB. Existing files are preserved and versioned releases accumulate.
2. Create `.env` from `.env.example` only if `.env` does not already exist. Set `PUID`/`PGID` to the archive owner's actual numeric IDs, and confirm `OS_ARCHIVE_DIR` resolves to the intended archive.
3. Run `docker compose config --quiet`, then `docker compose build updater`.
4. Run `docker compose run --rm updater check`. Read automatic-provider errors; manual entries are expected. Resolve any server-specific connectivity failures without bypassing checksum verification.
5. Start `docker compose up -d updater` and follow `docker compose logs -f --tail=100 updater`. It starts its first monthly update immediately.
6. Verify `Operating-Systems/update-report.json`, per-target `Current/<id>/latest.json`, actual image files and `.os-archive-month`. Container startup alone is not proof of a completed update. The month marker is written only when all selected automatic providers succeeded; failures retry daily.

The updater has no web UI and needs no published ports, reverse proxy or cron entry. The daemon uses UTC calendar months and checks daily. Use a Compose override with `--only` if a smaller recurring selection is wanted; examples are in the README. Stop the daemon before any one-shot writer run.

## Existing validation

- Standard-library unit tests cover checksum formats, corruption handling, atomic publication/reuse, path boundaries, source-failure isolation, crash lock release, beta exclusion, LTS selection and mandatory GitHub hashes.
- Compose configuration parsed locally on Windows; this is not Debian deployment validation.
- Live small downloads succeeded for Alpine minirootfs x86_64 and both netboot.xyz images. They are already in the shared archive's `Current` folder.
- `check` discovers metadata/checksums; it does not download or boot every ISO. Large media downloads and monthly background completion remain server acceptance steps.
- Clonezilla's checksum page initially resolved successfully, then returned HTTP 403 from this workstation. Check its two targets from Debian before starting the full schedule; a continuing failure keeps the overall monthly cycle pending while other targets still update. Do not claim all sources passed or disable hash verification to hide that error.

Do not delete, rename or move the pre-existing collection as part of launch. The new layout is additive; the unsupported historical, account-based and specialised downloads are listed explicitly in `CATALOG.md`.
