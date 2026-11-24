"""Plan/apply a reversible, rename-only migration of the original OS collection."""
import argparse
import json
from pathlib import Path
import re
import time

from archive import BASE, atomic_json, digest_file, lock, safe_child, versioned_path


BUNDLES = {
    'Ventoy2Disk': 'Tools/Ventoy/Windows/Ventoy2Disk',
    'Windows/Vmware': 'Virtual-Machines/Windows/VMware',
    'Windows/Win7HPx64': 'Installers/Windows/Windows7',
    'Windows/xpSp3': 'Installers/Windows/XP-SP3',
    'Windows/Microsoft_Windows_10_Enterprise_Version_21H2_X64-CYGiSO': 'Installers/Windows/Windows10-Enterprise-21H2',
    'Unix/macOS/Vmware': 'Virtual-Machines/macOS/VMware',
    'Unix/macOS/unlocker-macos-master-forVMware-unlocker': 'Tools/macOS/VMware-Unlocker',
}


def classify(relative, catalog):
    name = relative.name
    low = name.lower()
    for item in catalog:
        if item.get('pattern') and re.fullmatch(item['pattern'], name, re.I):
            return item['path']
    if 'raspios' in low:
        arch = 'arm64' if 'arm64' in low else 'armhf'
        edition = '-full' if 'full' in low else '-lite' if 'lite' in low else ''
        return 'ARM/RaspberryPiOS/' + arch + edition
    rules = [
        (r'imager-.*\.exe', 'Tools/RaspberryPi/Imager'),
        (r'clonezilla-live-\d+-[a-z]+-amd64.iso', 'Tools/Clonezilla/alternative-amd64-iso'),
        (r'retropie.*-(rpi[^.]+)\.img\.gz', lambda m: 'ARM/RetroPie/' + m[1]),
        (r'alpine-rpi-.*-(armhf|armv7|aarch64)\.tar\.gz', lambda m: 'ARM/Alpine/RPi-' + m[1] + '-tar'),
        (r'ubuntu-.*preinstalled-server-armhf\+raspi.img.xz', 'ARM/Ubuntu/raspi-armhf'),
        (r'ubuntu-[0-9.]+-(desktop|(?:live-)?server)-(i386|amd64)\.iso', lambda m: 'Installers/Linux/Ubuntu/' + m[2] + '-' + m[1].removeprefix('live-')),
        (r'ubuntu-[0-9.]+-server-amd64.iso', 'Installers/Linux/Ubuntu/amd64-server'),
        (r'ubuntu_game_pack.*', 'Installers/Linux/Ubuntu-GamePack'),
        (r'debian-.*netinst-(cd-usb|basic-ethernet-only|with-non-free-firmware).iso', lambda m: 'Installers/Linux/Debian/custom-' + m[1]),
        (r'.*debian-firmware.zip', 'Installers/Linux/Debian/firmware'),
        (r'archlinux-bootstrap.*', 'Installers/Linux/Arch/bootstrap-x86_64'),
        (r'archlinux-[0-9.]+-x86_64.iso', 'Installers/Linux/Arch/x86_64'),
        (r'fedora-workstation-live-x86_64-.*.iso', 'Installers/Linux/Fedora/Workstation-x86_64'),
        (r'manjaro-kde-[0-9.]+-[0-9]+-linux[0-9]+-x86_64.iso', 'Installers/Linux/Manjaro/KDE-x86_64'),
        (r'openmediavault_[0-9.]+-amd64.iso', 'Installers/Linux/OpenMediaVault/amd64'),
        (r'systemrescue-[0-9.]+-amd64.iso', 'Tools/SystemRescue/amd64'),
        (r'elementaryos.*', 'Installers/Linux/elementaryOS'),
        (r'caine.*', 'Tools/CAINE'),
        (r'rhel-.*', 'Installers/Linux/RHEL'),
        (r'centos-7.*', 'Installers/Linux/CentOS-7'),
        (r'slax.*', 'Installers/Linux/Slax'),
        (r'slitaz-rolling-core64.iso', 'Installers/Linux/SliTaz/core64'),
        (r'slitaz-rolling.iso', 'Installers/Linux/SliTaz/standard'),
        (r'slitaz.*', 'Tools/SliTaz'),
        (r'tails-amd64-.*-for-vm.iso', 'Installers/Linux/Tails'),
        (r'tails-amd64-[0-9.]+.iso', 'Installers/Linux/Tails'),
        (r'tails-signing.key', 'Tools/Signing-Keys/Tails'),
        (r'freebsd-.*qcow2-vmware.xz', 'Virtual-Machines/BSD/FreeBSD/VMware-amd64'),
        (r'freebsd-.*disc1.iso.xz', 'Installers/BSD/FreeBSD/amd64-disc1-xz'),
        (r'(?:big sur|macos).*', 'Installers/macOS'),
        (r'unlocker-macos-master.zip', 'Tools/macOS/VMware-Unlocker-Source'),
        (r'windows-11.iso', 'Installers/Windows/Windows11'),
        (r'windows 98.*', 'Installers/Windows/Windows98-SE'),
        (r'freedos.*', 'Installers/DOS/FreeDOS/LiveCD'),
        (r'(?:mediacreationtool|windows11installationassistant|windowspchealthcheck).*', 'Tools/Windows/Installer-Utilities'),
        (r'hiveos.*', 'Installers/Linux/HiveOS'),
        (r'lakka.*', 'ARM/Lakka/RPi'),
        (r'libreelec-rpi2.*', 'ARM/LibreELEC/RPi2'),
        (r'libreelec-rpi4.*', 'ARM/LibreELEC/RPi4'),
        (r'medicat.*', 'Tools/MediCat'),
        (r'memtest86.*', 'Tools/MemTest86/ISO'),
        (r'openwrt-lede.*', 'Installers/Linux/OpenWrt-LEDE/x86-64-bios-squashfs'),
        (r'steamdeck-recovery.*', 'Tools/SteamDeck/recovery'),
        (r'steamdeck-repair.*', 'Tools/SteamDeck/repair'),
        (r'hirenbootcd.*', 'Tools/HirensBootCD/amd64'),
        (r'falconfour.*', 'Tools/FalconFour'),
        (r'zealos-\d.*', 'Installers/Other/ZealOS'),
        (r'(?:temple-os_distro.iso|tos_supplementaliso.zip)', 'Installers/Other/TempleOS'),
        (r'(?:make_tosz|tosz|tosz.cpp|qemu.zip)', 'Tools/TempleOS'),
    ]
    for pattern, target in rules:
        match = re.fullmatch(pattern, name, re.I)
        if match:
            return target(match) if callable(target) else target
    raise ValueError(f'Unclassified file: {relative}')


def snapshot(root):
    result = {}
    for path in root.rglob('*'):
        relative = path.relative_to(root)
        if relative.parts[0] == '.organization' or path.name == '.os-archive.lock':
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f'Linked path requires separate review: {relative}')
        if path.is_file():
            stat = path.stat()
            result[relative.as_posix()] = {'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns}
    return result


def plan(root, catalog):
    moves = []
    bundles = []
    for source, destination in BUNDLES.items():
        path = safe_child(root, source)
        if path.exists():
            moves.append({'source': source, 'destination': destination})
            bundles.append(path)
    managed = {}
    for item in catalog:
        source = safe_child(root, 'Current/' + item['id'])
        if source.exists():
            moves.append({'source': source.relative_to(root).as_posix(), 'destination': item['path']})
            managed[item['path']] = source
    candidates = {}
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root)
        if not path.is_file() or any(path.is_relative_to(bundle) for bundle in bundles):
            continue
        if relative.parts[0] not in {'Arm', 'Linux', 'Unix', 'Windows', 'Temple-OS'} and len(relative.parts) > 1:
            continue
        if relative.parts[0] in {'Arm', 'ARM'} and len(relative.parts) > 2:
            continue
        if path.name.startswith('.') or path.name in {'update-report.json', 'README.md', 'ARCHIVE-LAYOUT.md'}:
            continue
        target = classify(relative, catalog)
        candidates.setdefault(target, []).append(path)
    for folder, files in candidates.items():
        for path in files:
            dest = safe_child(root, folder + '/' + path.name)
            if folder in managed and (managed[folder] / path.name).exists():
                dest = versioned_path(dest.parent, path.name, digest_file(path, 'sha256'))
            moves.append({'source': path.relative_to(root).as_posix(), 'destination': dest.relative_to(root).as_posix()})
    validate(root, moves)
    return moves


def merge_legacy_plan(root):
    moves = []
    legacy = safe_child(root, 'Legacy')
    if legacy.exists():
        for source in sorted(legacy.rglob('*')):
            if not source.is_file():
                continue
            dest = safe_child(root, source.relative_to(legacy))
            if dest.exists():
                dest = versioned_path(dest.parent, dest.name, digest_file(source, 'sha256'))
            moves.append({'source': source.relative_to(root).as_posix(),
                          'destination': dest.relative_to(root).as_posix()})
    validate(root, moves)
    return moves


def validate(root, moves):
    destinations = set()
    for move in moves:
        source = safe_child(root, move['source'])
        dest = safe_child(root, move['destination'])
        key = str(dest).casefold()
        if not source.exists():
            raise ValueError(f'Missing source: {source}')
        if dest.exists() or key in destinations:
            raise ValueError(f'Destination collision: {dest}')
        if dest.is_relative_to(source):
            raise ValueError('Cannot move a directory into itself')
        destinations.add(key)


def apply(root, moves):
    validate(root, moves)
    before = snapshot(root)
    state = safe_child(root, '.organization')
    state.mkdir(exist_ok=True)
    stamp = str(time.time_ns())
    atomic_json(state / (stamp + '-plan.json'), moves)
    atomic_json(state / (stamp + '-before.json'), before)
    journal = state / (stamp + '-moves.jsonl')
    for move in moves:
        source = safe_child(root, move['source'])
        dest = safe_child(root, move['destination'])
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            raise ValueError(f'Destination appeared during migration: {dest}')
        # Both resolved paths are within this explicit archive. Rename on the same
        # filesystem; never fall back to copying/deleting large directory trees.
        source.rename(dest)
        with journal.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(move) + '\n')
            stream.flush()
    # Windows shares preserve the old spelling when ARM is created beneath Arm.
    for child in root.iterdir():
        if child.name == 'Arm':
            upper = safe_child(root, 'ARM')
            if upper.exists() and not child.samefile(upper):
                # On case-sensitive Debian these are separate directories; the
                # original empty Arm container is removed by cleanup below.
                continue
            temp = safe_child(root, '.arm-case-' + stamp)
            child.rename(temp)
            temp.rename(upper)
    after = snapshot(root)
    for old, stat in before.items():
        destination = old
        for move in moves:
            if old == move['source'] or old.startswith(move['source'] + '/'):
                destination = move['destination'] + old[len(move['source']):]
                break
        # A share may return a different case for the ARM top-level folder.
        actual = next((v for k, v in after.items() if k.casefold() == destination.casefold()), None)
        if actual != stat:
            raise ValueError(f'Post-move verification failed: {old} -> {destination}')
    if len(after) != len(before):
        raise ValueError('File count changed during migration')
    atomic_json(state / (stamp + '-verified.json'), {'files': len(after), 'bytes': sum(v['bytes'] for v in after.values()), 'moves': len(moves)})
    # Remove only empty original containers, never directories containing files.
    for old in ['Arm', 'Linux', 'Unix', 'Windows', 'Temple-OS', 'Current', 'Legacy']:
        path = safe_child(root, old)
        if path.exists():
            for directory in sorted((p for p in path.rglob('*') if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
                try:
                    directory.rmdir()
                except OSError:
                    pass
            try:
                path.rmdir()
            except OSError:
                pass
    return {'files': len(after), 'moves': len(moves), 'journal': str(journal)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=str(BASE.parent.parent / 'Operating-Systems'))
    parser.add_argument('--catalog', default=str(BASE / 'catalog.json'))
    parser.add_argument('--apply', action='store_true', help='Apply after validating the entire move plan')
    parser.add_argument('--merge-legacy', action='store_true', help='Merge the previous age-based layout into product folders')
    args = parser.parse_args()
    root = Path(args.root).resolve(strict=True)
    catalog = json.loads(Path(args.catalog).read_text())
    with lock(root):
        moves = merge_legacy_plan(root) if args.merge_legacy else plan(root, catalog)
        if args.apply:
            print(json.dumps(apply(root, moves)))
        else:
            print(json.dumps(moves, indent=2))


if __name__ == '__main__':
    main()
