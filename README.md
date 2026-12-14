# OS Archive Tool

![Operating-system logos around an archive server, optical disc and USB recovery drive, including Windows, Apple, Linux, Debian, Ubuntu, Fedora, Arch, Mint, BSD and Raspberry Pi](docs/screenshots/os-archive-tool-overview.png)

Licensed under the [MIT License](LICENSE). This license covers the tool and its documentation; downloaded operating-system images and third-party tools retain their own licenses.

An installation-media and USB recovery archive updater: monthly OS updates and weekly tool updates for the existing `Operating-Systems` archive. It uses publisher metadata and SHA256/SHA512 checksums, runs on Debian through Docker Compose, and also supports Python 3.11+ on Windows or Linux.

The catalog contains **91 automatic targets and 20 manual entries**. An automatic target is one architecture/edition/device selection, not necessarily a new download on every run. Verified existing files are reused. This updates downloaded media, not installed operating systems, VMs, USB sticks, or Ventoy installations.

## Debian service

The existing shared checkout is deployed on the Debian Docker engine. See [DEPLOYMENT.md](DEPLOYMENT.md) for paths, permissions, configuration, maintenance, and completion checks. Windows and Debian access the same files; no second checkout or `git pull` is needed to transfer edits.

For first-time setup only, from the repository directory:

```sh
# Preserve an existing configuration.
if [ ! -e .env ]; then cp .env.example .env; fi
id
# Set OS_ARCHIVE_DIR to the archive path visible to the Docker daemon.
# Set PUID/PGID to the numeric archive owner IDs.
docker compose config --quiet
docker compose build updater
docker compose run --rm updater check
docker compose up -d updater
docker compose logs -f --tail=100 updater
```

The first full update can download **many tens of gigabytes**. No web UI, published ports, reverse proxy, host cron, or sudo is required. `restart: unless-stopped` restarts the service after a Docker/server restart.

### Schedule

One daemon makes a scheduling decision every 24 hours and holds the single archive writer lock throughout its lifetime. There is no extra cron entry or competing tools container.

- **Monthly OS/full pass:** if `.os-archive-month` is not the current UTC calendar month, run the full selected catalog, including tools. Failed or pending targets keep the pass incomplete and it retries daily.
- **Weekly tools:** once the full month is successful, targets with `cadence: "weekly"` are checked on the first daily check in each new UTC ISO calendar week. `.os-archive-tools-week` records a successful tools week. Failed weekly passes retry daily without invalidating the successful OS month.
- A successful full pass also satisfies that week's tools check. No duplicate tools pass is performed immediately afterward, even if another source made the full pass unsuccessful.

This is calendar-based, not a fixed wall-clock timer. Stop the daemon before a one-shot `sync`; its lock remains held while sleeping.

## What is updated

Every target, exact destination, publisher, and manual-download reason is listed in [CATALOG.md](CATALOG.md).

| Coverage | Automatic selections |
| --- | --- |
| Debian and Ubuntu | Debian 12 and 13, netinst and DVD-1; newest and previous Ubuntu LTS, desktop and server |
| Other desktops/installers | Fedora Workstation and KDE; Mint Cinnamon/Xfce; Arch; Manjaro KDE; Deepin; Pop!_OS generic/NVIDIA; EndeavourOS; MX Xfce; Zorin Core; openSUSE Leap/Tumbleweed network installers; NixOS minimal |
| Server/storage/network media | Fedora Server DVD; Rocky/AlmaLinux minimal; Alpine; Proxmox VE; OpenMediaVault; OpenWrt x86-64 BIOS squashfs |
| BSD installers | FreeBSD disc1 and compressed USB memstick; OpenBSD amd64 ISO/USB and i386 USB; NetBSD amd64 ISO and compressed amd64/i386 USB images |
| DOS and older hardware | FreeDOS CD/USB/floppy editions plus an EDR-DOS bootable floppy image; these are two OS products, not seven different DOS systems |
| Security/privacy | Kali netinst/everything, VMware bundle, and three Pi targets; Parrot Security; Tails ISO |
| ARM/boards | Raspberry Pi OS 32/64-bit desktop/lite/full; Alpine variants; Armbian UEFI arm64 Ubuntu GNOME/Debian minimal; LibreELEC Pi2/Pi4 |
| Boot/recovery tools | Clonezilla ISO/ZIP, GParted, SystemRescue, Hiren's BootCD PE, Ventoy Windows ZIP, netboot.xyz ISO/USB, Rescuezilla, Memtest86+ x86-64/i586 packaged ISOs, Super Grub2 Disk, Rescatux, and Grml |
| Independent systems | EDR-DOS (DOS lineage), Haiku (BeOS-inspired), ReactOS (NT-compatible), OpenIndiana (illumos/Solaris), and ZealOS |

**The 16 automatic tool targets are checked weekly**, and are included in the full monthly pass. CAINE, Steam Deck recovery, PassMark MemTest86, and FalconFour remain manual. The full MediCat bundle and its separate installer launcher are weekly targets; neither modifies a prepared USB. DragonFly BSD and SvarDOS are documented manual additions until suitable publisher HTTPS/SHA256/SHA512 metadata is available. Other manual entries cover Windows, macOS, RHEL, elementary OS, historical collections, and products still requiring dedicated provider handling. Their presence in the catalog does not mean they are automatically downloaded.

### Variety means different OS products

Target counts are not OS counts. FreeDOS LiveCD, FullUSB, LiteUSB, LegacyCD, FloppyEdition and BonusCD all belong to **one FreeDOS product**. The same applies to architectures, desktop/server media and point-release series. The generated catalog now lists **34 automatically managed OS products/distributions**, excluding tools and manual-only entries and counting media/CPU variants once. Many are Linux distributions; this does not mean 34 independent kernels.

The independent additions deliberately cover other lineages:

| Product | What is archived | Maturity/limitations |
| --- | --- | --- |
| EDR-DOS | Publisher boot-floppy image ZIP from SvarDOS/edrdos releases | Enhanced DR-DOS lineage; not a FreeDOS edition or the complete SvarDOS distribution |
| Haiku | x86-64 anyboot ISO from the publisher's current milestone page | Official beta; excludes nightly builds |
| ReactOS | Official i386 release ZIP | Alpha NT-compatible OS; not Microsoft Windows and not a Linux distribution |
| OpenIndiana | Advertised Hipster GUI ISO, copied from an official Princeton mirror | illumos/OpenSolaris-derived OS; follows the publisher's advertised image date |

The beta/alpha labels appear in catalog documentation, run reports and archive `latest.json` pointers. They are experimental systems, not replacements for production Windows/Linux installations. Publisher formats and existing files remain unchanged.

SvarDOS remains manual until a suitable verified release source is available. The separate modern DR DOS 9 project is also recorded as manual because no publisher SHA256/SHA512 release feed was found. Classic commercial DOS media and owner-provided images remain untouched; an empty manual catalog entry does not mean its files were downloaded.

### USB diagnostics and MediCat

The weekly set includes three additional bootable ISOs: **Super Grub2 Disk**, **Rescatux**, and **Grml full amd64**. These are separate toolkits, not extra CPU/media variants of an existing product. Weekly means checking for newly published releases; it does not imply the publisher releases a new version every week.

| Toolkit | Useful for | Archived format |
| --- | --- | --- |
| Super Grub2 Disk | Finding and booting installed systems when their normal bootloader fails | Classic multiarch ISO |
| Rescatux | Guided Linux/Windows recovery and boot-repair utilities | ISO |
| Grml | Command-line system, filesystem, RAID/LVM and network administration | Full amd64 ISO |
| SystemRescue | General system/filesystem rescue | ISO |
| Hiren's BootCD PE | Windows PE recovery and diagnostics | ISO |
| Memtest86+ | RAM testing | Publisher ZIP containing a bootable ISO |
| Clonezilla / Rescuezilla | Backup, restore and disk imaging | ISO or publisher package |
| GParted | Partition inspection and editing | ISO |

Memtest86+ tests RAM; Rescuezilla provides backup/restore imaging; GParted handles partitions; SystemRescue and Hiren's BootCD PE provide recovery/diagnostic environments; Clonezilla handles imaging; Ventoy/netboot.xyz help boot media. Memtest86+ is a separate product from the manual PassMark MemTest86 entry.

The full **MediCat toolkit** is checked weekly alongside the other automatic tools. Release discovery reads the official installer's published release table and ignores empty future-release placeholders. For v21.12, SHA256 comes from the publisher's [merged checksum implementation](https://github.com/mon5termatt/medicat_installer/pull/41), fetched from its immutable commit. This corrects the earlier launcher-only limitation. Existing matching bundles are verified and reused; missing bundles use the publisher-listed HTTPS mirror, which can return HTTP 403. A newly published version without a matching publisher SHA256 produces a visible error until strong checksum metadata is supported; the old checksum is never reused for it. This is release checking, not updating individual programs inside an existing MediCat bundle.

**Keep historical toolkits:** every existing and subsequently downloaded version stays in its product folder, including MediCat. Older toolkits can retain components removed from later releases. No specific removed component/version has been identified, so the service does not guess which older bundle to download or delete any historical copy. The `latest.json` pointer identifies the newest successfully verified target; it does not remove older files. The separate `MedicatInstaller.exe` launcher is SHA256-verified from GitHub and never executed. The service never modifies a prepared USB or unpacks/patches a toolkit in place.

FreeDOS, Memtest86+, and some BSD downloads are publisher ZIPs or compressed images. They remain in that format in the archive; extract/decompress them manually when preparing media. A raw USB installer image normally needs writing to a device; an ISO may work with Ventoy depending on the product. Download/checksum verification does not establish boot compatibility. The service never formats or writes a USB device.

### Desktop, server, and hardware editions

Debian's installer can install either a desktop or a server: select a desktop environment for a desktop, or omit it and select services such as SSH for a server. Netinst is smaller and downloads most packages; DVD-1 includes many packages locally, though additional packages may still require a network. Both formats remain enabled for Debian 12 and 13.

Ubuntu Desktop and Server are separate images, and both are enabled. Fedora Workstation/KDE and Server DVD are separate targets. Rocky and AlmaLinux use minimal media. Pop!_OS generic and NVIDIA media remain separate. An amd64 image does not replace an older i386 image, and Pi/ARM images are never substituted across boards.

## Release series and retention

The default policy fetches the newest configured stable release for each automatic target, with these explicit series selections:

| Family | Selection | Progress pointers in each edition folder |
| --- | --- | --- |
| Debian 13 | Newest available 13.x point release, netinst and DVD-1 | `latest.json` |
| Debian 12 | Newest available 12.x point release, netinst and DVD-1 | `latest-12.json` |
| Ubuntu current LTS | Newest even-year April LTS, desktop and server | `latest.json` |
| Ubuntu previous LTS | Preceding LTS series, newest point release, desktop and server | `latest-previous-lts.json` |

Configure optional series in `catalog.json`:

- Debian uses `kind: "debian"` and `release_series: "12"`, `"13"`, or `"latest"`. Numbered series stay pinned to that major release, using current publisher media or its official archive. Debian 14 will not silently replace a configured Debian 13 target.
- Ubuntu uses `kind: "ubuntu"` and `lts_offset: 0` (the default) for the newest LTS, or `lts_offset: 1` for its predecessor. Point releases are grouped by LTS series before selection: the predecessor of 26.04 is 24.04, not an earlier 26.04 point release. Larger offsets select earlier listed LTS series.
- To add a series, copy its edition target, assign a unique `id`, keep its product/edition `path`, and set a distinct `metadata_file`. This prevents an older series from replacing the primary target's `latest.json` pointer. Regenerate the catalog documentation afterward.

**Selection does not perform deletion.** Superseded automatic downloads and existing manually downloaded files are retained, including older hardware images. All versions stay together within their product/edition/device folder. There is no automatic pruning, age-based movement, or conversion to a `Legacy` folder.

If a publisher reuses a filename with changed bytes, the original path is preserved and the new verified download receives a digest suffix, such as `netboot.xyz-<hash>.iso`. Software pinned to an older path can keep using it. Retained files continue to consume disk space.

## Archive layout and verification

```text
Operating-Systems/
  Installers/
    Linux/
      Debian/amd64-netinst/       # All versions; latest.json and latest-12.json
      Debian/amd64-dvd/
      Ubuntu/amd64-desktop/       # Current/previous LTS; existing older versions
      Ubuntu/amd64-server/
      Ubuntu/i386-desktop/        # Preserved manually held hardware options
      Ubuntu/i386-server/
      Tails/                     # Includes historical for-vm.iso media
    BSD/FreeBSD/amd64-disc1/
    Windows/Windows11/
    Other/ZealOS/
    macOS/
  ARM/                           # Product, then architecture/device/edition
  Tools/                         # Recovery products directly under Tools/<product>
  Virtual-Machines/              # Ready-made VM disks and bundles
  .organization/                 # Local move journals and verification inventories
    quarantine/                  # Invalid files preserved during an explicit audit
  update-report.json
  .os-archive-month
  .os-archive-tools-week
  tools-update-report.json        # Last tools-only pass; full passes use update-report.json
  .os-archive.lock
```

Tails ISO media belongs under `Installers/Linux/Tails`, including an ISO named `for-vm.iso`. Ready-made VMDK/QCOW2 disks and VM bundles belong under `Virtual-Machines`. OpenBSD uses separate architecture folders because amd64 and i386 publishers reuse filenames such as `install80.img`. Architecture/edition folders distinguish usable variants; release numbers remain in filenames rather than separate age folders. Bundles, multipart archives, and extracted tools retain their internal paths.

Keep publisher formats unchanged: ISOs remain raw, compressed images stay compressed, and ZIP/7z/VM bundles remain in their original formats. The updater never extracts, recompresses, boots, or executes downloaded media.

Downloads stream into a destination-local `.part` file. Length is checked when supplied and the publisher digest must match before publication. Handled download failures discard the partial file; abrupt termination can leave one behind. Interrupted transfers restart from zero; resume is not supported. Known-size downloads require their size plus a 512 MiB free-space reserve.

Checksums and final download URLs must use HTTPS. Missing hashes, ambiguous images, and changed provider formats produce visible errors. **PGP signatures are not verified**; matching a publisher checksum does not establish independent signing-key authentication or prove an image boots.

Quarantine was created by explicit archive review, not by an automatic scanner. Invalid historical downloads are preserved there with original paths, reasons, and hashes; the updater neither silently repairs them nor counts them as successful downloads.

## Commands and progress

```sh
# Metadata discovery only: no image downloads or archive report changes.
docker compose run --rm updater check
docker compose run --rm updater check --tools
docker compose run --rm updater check --only debian-12-amd64-netinst ubuntu-previous-lts-amd64-desktop

# One update now: stop the daemon to release its writer lock.
docker compose stop updater
docker compose run --rm updater sync
# Or: docker compose run --rm updater sync --tools
docker compose start updater

# File paths and sizes, including local journals/quarantine; no image hashing.
docker compose run --rm updater inventory > inventory.jsonl

# Current service and per-target results.
docker compose ps
docker compose logs --tail=100 updater
```

Each completed/failed target prints a JSON status record; the qBittorrent handoff also emits periodic `torrent-progress` events. `check` reports metadata availability, not completed downloads. `sync` writes `update-report.json` **only after the entire selected pass finishes**; during a pass, the previous report may still be present. An explicit `--only` subset sync replaces the full report with that subset. `sync --tools` instead writes `tools-update-report.json` and preserves the full monthly report. Per-target `latest*.json` pointers update after verification, and a growing `.part` file demonstrates an active transfer.

`.os-archive-month` records the most recent fully successful UTC month for the selected targets. A running container alone proves neither completion nor success. One-shot `check`/`sync` exit nonzero if an automatic target fails or a torrent is still pending; manual entries are informational. One-shot syncs do not update either scheduling marker. The weekly tools report is written only by a tools-only pass; tool results in a full pass appear in the full report. See [DEPLOYMENT.md](DEPLOYMENT.md) for report inspection and forcing a new pass after catalog changes.

For a smaller recurring set, use a Compose override:

```yaml
services:
  updater:
    command: [daemon, --only, debian-amd64-dvd, ubuntu-lts-amd64-desktop, proxmox]
```

The scheduling markers then describe that selection, not every automatic target. Remove the override to restore the full set and force another pass if the period was already marked successful. `--tools` is only for one-shot check/sync; the main daemon schedules weekly tools itself.

## Optional qBittorrent handoff

Kali Everything is officially BitTorrent-only; a checksum entry does not imply an HTTPS ISO exists. Its `kali-torrent` target fetches the publisher's HTTPS `.torrent` and SHA256 metadata, validates an exact-name single-file v1 torrent, and delegates the transfer to an existing qBittorrent service. No BitTorrent library is added to the updater image.

Enable the optional [compose.qbittorrent.yaml](compose.qbittorrent.yaml) override through ignored `.env` (Debian uses a colon-separated `COMPOSE_FILE`):

```dotenv
COMPOSE_FILE=compose.yaml:compose.qbittorrent.yaml
QBITTORRENT_URL=http://qbittorrent:8089
QBITTORRENT_CATEGORY=os-archive
QBITTORRENT_SAVE_PATH=/downloads/qbit/os-archive
OS_ARCHIVE_TORRENT_DIR=/srv/samba/media/unsorted/qbit/os-archive
```

The existing qBittorrent container must be on `homelab`, with `/downloads` backed by `/srv/samba/media/unsorted`. The override joins the updater to that network and mounts only the dedicated host staging directory read-only at `/torrent-staging`. Preserve existing qBittorrent access controls. Optional `QBITTORRENT_USERNAME` and `QBITTORRENT_PASSWORD` can be supplied in ignored `.env` when API login is required; do not put credentials in the URL or catalog.

Each torrent is assigned category `os-archive`, tag `os-archive-tool`, and a separate infohash folder under the configured save path. The integration only adopts torrents matching its category, tag, infohash, exact filename, and save path. It does not change global preferences, edit unrelated categories/torrents, or delete completed/staged media. Existing qBittorrent seeding policy still applies.

While waiting, JSON `torrent-progress` events show received bytes, rate, and state every 30 seconds. The default wait limit is five minutes (`QBITTORRENT_TIMEOUT_SECONDS` in the updater environment); an unfinished torrent is reported as `pending`, keeps downloading in qBittorrent, and does not prevent the remaining catalog targets from running. The monthly pass stays incomplete and retries daily until the staged ISO can be verified. Once complete, the updater copies the staged ISO into its archive-local `.part`, checks its length and publisher SHA256, and publishes atomically. A completed torrent alone is not archive verification. Retaining both staging and archived copies uses additional disk space. Ordinary HTTPS targets keep their existing workflow.

## Development and maintenance

```sh
python -m unittest discover -s tests -v
python generate_catalog.py
```

`CATALOG.md` is generated from `catalog.json`; do not maintain target counts or rows by hand. The generator runs locally without network or archive access. Add providers using official stable metadata, exact architecture/edition/device matching, mandatory SHA256/SHA512, and focused tests. Run `check --only <id>` before enabling downloads. Resolver-specific constraints are recorded in [AGENTS.md](AGENTS.md).

After code/catalog edits, rebuild on the Debian engine with `docker compose up -d --build updater`. A running pass retains the catalog loaded at its start. Recreating the service interrupts an active transfer, so prefer a completed-download boundary when practical. Changes only to `.env`/Compose require `docker compose up -d updater`; documentation-only changes do not require a rebuild or restart.

On Windows, `python archive.py check` and `python archive.py sync` default to `../../Operating-Systems`. An explicit path can be supplied with `--root "S:\Documents\prodigy\Coding-Programming\Operating-Systems"`. Prefer the Debian daemon for unattended operation while Windows is off.

The archive is already organized. Do not rerun migration as deployment or monthly maintenance. `organize.py` is a separate rename-only migration utility for old layouts; its preview is read-only and `--apply` requires a reviewed plan with no active writer. Existing move plans, journals, before/after inventories, and quarantine records live under `.organization`. Preserve them and verify original paths are absent before reversing a recorded move.

Catalog/code changes belong in Git. Images, `.env`, inventories, local check results, and runtime reports do not. See [DEPLOYMENT.md](DEPLOYMENT.md#troubleshooting) for permissions, provider errors, locks, and disk-space checks.
