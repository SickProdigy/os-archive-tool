# OS Archive Tool

Monthly installation-media updates for the existing `Operating-Systems` collection. Uses Python's standard library, publisher release metadata and SHA256/SHA512 checksums. Runs unattended on Debian with Docker Compose; the same CLI also runs on Windows with Python 3.11 or newer.

This updates **downloaded installation media**, not installed operating systems, virtual machines, USB sticks or Ventoy installations.

## Start on Debian

Use this existing shared checkout; Windows and Debian see the same source files. From the repository directory:

```sh
cp .env.example .env
id
# Edit .env: set PUID and PGID to the archive owner's numeric IDs.
# OS_ARCHIVE_DIR defaults to ../../Operating-Systems, relative to this repository.
docker compose build updater
docker compose run --rm updater check
docker compose up -d updater
docker compose logs -f --tail=100 updater
```

The daemon runs immediately if it has not completed an update this UTC calendar month. It checks daily thereafter, updating once in each new month. A failed source does not stop the remaining sources; a failed monthly run is retried the following day. Successfully downloaded files are hashed and reused. `restart: unless-stopped` brings the service back after a Docker/server restart. No host cron, sudo or open network ports are needed. This adds a monthly media-download job; it does not change any other Compose stack.

The first full run can download **many tens of gigabytes**, particularly Debian DVD, Kali everything/VM, desktop distributions and ARM images. All automatic catalog entries are selected by default. To run a smaller scheduled selection, add a Compose override, for example:

```yaml
# compose.override.yaml
services:
  updater:
    command: [daemon, --only, debian-amd64-netinst, ubuntu-lts-amd64-desktop, proxmox]
```

After changing the catalog or Python code, run `docker compose up -d --build updater`. After changing only `.env` or Compose configuration, run `docker compose up -d updater`.

## Layout, formats and retention

```text
Operating-Systems/
  Installers/
    Linux/Debian/amd64-netinst/
      debian-<version>-amd64-netinst.iso
      latest.json
    BSD/FreeBSD/amd64-disc1/
    Windows/Windows11/
    Other/ZealOS/
  ARM/                       OS, then architecture/device/edition
    RaspberryPiOS/arm64-lite/
    Kali/raspberry-pi-arm64/
    RetroPie/rpi4_400/
  Recovery/                  Clonezilla, GParted, Hiren's, SystemRescue, etc.
  Tools/                     Ventoy, netboot.xyz, MemTest86, installer utilities
  Virtual-Machines/          Linux, BSD, Windows and macOS VM bundles
  .organization/             Local move journal and before/verification inventories
  update-report.json
  .os-archive-month
  .os-archive.lock
```

Every catalog entry has an explicit `path`. All versions remain together in its product/edition/device folder. Updates never relocate existing images based on age. Historical Windows/macOS media, CentOS 7 and TempleOS live in the same Installer hierarchy as other systems. Special boards, architectures, installer types and editions stay distinct. VM bundles, multipart archives and extracted tools retain their internal directory structure. The newest locally held image is not necessarily the newest upstream release.

Keep the publisher's original file format: ISOs stay raw for mounting, flashing or Ventoy; compressed `.img.xz`, `.img.gz` and `.img.bz2` images stay compressed; ZIP/7z distributions remain archives. Existing extracted tools and VM files remain extracted. The tool never extracts, recompresses or executes downloaded media.

A verified update adds the new release alongside older ones. Existing filenames and paths remain unchanged, including when a publisher reuses a fixed filename: changed content is saved with a digest suffix (for example, `netboot.xyz-<hash>.iso`). `latest.json` points to the latest successfully verified file and its publisher URL/hash. Software pinned to an older ISO can keep using that path. No automatic movement, replacement or pruning of existing images is performed; retained versions continue to consume disk space.

Downloads stream to a `.part` file in the destination directory, verify length when supplied and verify the publisher digest before publication. Failed downloads discard the partial file. Interrupted transfers restart from zero; there is no resume. A kernel lock prevents overlapping writers and releases automatically after a crash. The lock file remains present; do not delete it while a writer is running.

Checksums are retrieved over HTTPS. This detects corruption against the publisher's metadata; **PGP signatures are not verified** and the tool does not claim independent signing-key authentication. Missing hashes, ambiguous assets and changed metadata produce errors instead of unverified downloads. Publisher mirror redirects must finish on HTTPS.

### Organization migration

The original shared collection was reorganized with `python organize.py --apply`, then its age-separated Legacy files were merged into their corresponding product folders with `python organize.py --merge-legacy --apply`. New migrations keep all versions together too. The migration validates every resolved source/destination stays inside the archive, refuses existing destination collisions before moving anything, and uses same-filesystem renames. It records a move plan, before inventory, completed move journal and verification result in `.organization`. Post-move checks compare each original file's size and modification time at its new path, plus the total file count; they do not rehash every large image. These local inventories are excluded from the source repository.

On a copy still using the old layout, stop any writer first and preview with `python organize.py`. Use `--apply` only after reviewing the plan; unknown files and collisions stop the migration. Running the preview on the already migrated archive returns an empty plan. If interrupted, inspect the saved plan and completed-move journal before resuming; do not blindly rerun a partial migration or overwrite destinations. To preview a merge from the previous age-separated layout, use `python organize.py --merge-legacy`; add `--apply` after reviewing it. Existing destination names are preserved and colliding incoming names get a hash suffix. Each logged move can be reversed by renaming its destination back to its source after verifying the original path is absent.

The moved Ventoy bundle contains sample USB-root paths in its plugin configuration. Those do not reference the old archive paths and were retained. Any external shortcuts or references outside this archive must use the new paths; `latest.json` and the catalog identify the current destinations.

## Commands

```sh
# Metadata discovery only; no image downloads or archive writes
docker compose run --rm updater check
docker compose run --rm updater check --only debian-amd64-netinst proxmox

# One update now (stop the daemon first to avoid its writer lock)
docker compose stop updater
docker compose run --rm updater sync
docker compose start updater

# Inventory paths and byte sizes without hashing large files
docker compose run --rm updater inventory > inventory.jsonl

# Validation
python -m unittest discover -s tests -v
```

On Windows, from this repository, `python archive.py check` and `python archive.py sync` automatically find `../../Operating-Systems`. Use `--root "S:\Documents\prodigy\Coding-Programming\Operating-Systems"` to supply an explicit path. Prefer the Debian daemon for unattended operation while the Windows PC is off.

One-shot `check` and `sync` exit nonzero if any selected automatic provider fails. A `manual` entry is informational and does not fail the run. Each source prints one JSON status record. `sync` writes `Operating-Systems/update-report.json`; a subset run replaces that report with its selected results. The daemon logs each run; `.os-archive-month` records the most recent fully successful calendar month. To force another daemon run within a completed month, stop it, remove only `.os-archive-month`, then start it. Ordinary one-shot `sync` does not alter that monthly marker.

## Catalog coverage

`catalog.json` explicitly tracks the families found in the existing collection. Each entry has a stable ID and either a resolver configuration or a manual-download reason/link. Architecture, board, desktop and installer type remain separate choices. The generated [CATALOG.md](CATALOG.md) lists every configured target and manual exception.

Automatic providers cover Debian netinst/DVD; latest Ubuntu LTS desktop/server; Alpine standard, minirootfs and Raspberry Pi variants; Raspberry Pi OS 32/64-bit desktop/lite/full; Kali netinst/everything/VMware and the three existing Pi targets; Fedora Workstation; Arch; Mint Cinnamon; Manjaro KDE; Deepin; Parrot Security; Tails ISO; FreeBSD disc1; Armbian UEFI arm64 Ubuntu GNOME/Debian minimal; Proxmox VE; OpenWrt x86-64 BIOS squashfs; LibreELEC Pi2/Pi4; Clonezilla ISO/ZIP; GParted; SystemRescue; OpenMediaVault; Hiren's; Ventoy Windows ZIP; netboot.xyz ISO/USB; and ZealOS BIOS/UEFI releases.

Ubuntu follows the newest even-year April LTS, including point releases. Armbian follows its `current` kernel channel with explicit stable Ubuntu/Debian codenames; extend the allowed codenames when a new stable base is adopted. LibreELEC excludes staged `.95` beta builds by matching the release version to its channel. FreeBSD excludes directories without final RELEASE checksums. Alpine and other filename patterns exclude alpha/beta/RC builds. GitHub providers require a SHA256 release-asset digest; an old asset without one fails visibly.

Manual entries are **not automatically updated**. They include account/interactive downloads (RHEL, Windows, macOS, elementary), historical collections (CentOS 7, TempleOS, Shrine, FalconFour), and products still needing dedicated metadata/format handling (CAINE, Slax, SliTaz, RetroPie, Lakka, HiveOS, Steam Deck recovery, MediCat, PassMark MemTest86, FreeDOS and Ubuntu GamePack). The FreeBSD VMware disk is also retained manually; the automatic FreeBSD target is disc1. These are explicitly documented limitations, not silently substituted editions. Existing unsupported old architectures stay archived; this tool does not pretend a new amd64 release replaces an old i386 image.

To add an automatic source, use its official stable release metadata and SHA256/SHA512 checksum, add an exact edition/architecture pattern, add a focused resolver test if needed, and run `check --only <id>` before enabling downloads. To exclude a source, use `--only` or remove its catalog entry. Catalog and code changes belong in Git; images, `.env`, inventory output and runtime reports do not.

## Troubleshooting

- **Permission denied:** compare `id` with `.env` PUID/PGID and the ownership/write permissions on the existing archive directory. This is the same server-local storage exported to Windows; it is not a second clone or a remote Docker bind mount.
- **Writer lock:** the daemon owns the archive while running. Stop it before a one-shot sync. Check for a running process/container rather than deleting the lock file.
- **HTTP, checksum or metadata error:** read the source's error record and retry `check --only <id>`. Do not bypass verification. Upstream pages and mirror availability can change.
- **Low disk space:** downloads with a known length require that size plus a 512 MiB reserve. Retained images consume space; no files are removed automatically.
- **No new monthly run:** inspect `.os-archive-month`, `update-report.json` and `docker compose logs updater`. Starting a container alone does not prove any image finished downloading.
