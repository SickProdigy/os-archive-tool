"""Regenerate CATALOG.md from catalog.json without network or archive access."""
import json
from pathlib import Path, PurePosixPath

BASE = Path(__file__).resolve().parent


def automatic_os_families(catalog):
    """Count products/distributions once, not their release/media/CPU variants."""
    families = set()
    for item in catalog:
        if item['kind'] == 'manual':
            continue
        parts = PurePosixPath(item['path']).parts
        if parts[0] == 'Installers':
            families.add(parts[2] if parts[1] in ('DOS', 'BSD', 'Linux', 'Other') else parts[1])
        elif parts[0] == 'ARM':
            families.add(parts[1])
        elif parts[0] == 'Virtual-Machines':
            families.add(parts[2] if parts[1] in ('Linux', 'BSD') else parts[1])
    return sorted(families, key=str.casefold)


def selection(item):
    if item['kind'] == 'manual':
        return item['reason']
    notes = []
    if item['kind'] == 'debian':
        series = item.get('release_series', 'latest')
        notes.append('Newest Debian release' if series == 'latest' else f'Newest Debian {series} point release')
    elif item['kind'] == 'ubuntu':
        offset = item.get('lts_offset', 0)
        notes.append('Newest Ubuntu LTS' if offset == 0 else f'Ubuntu LTS {offset} series before newest; latest point release')
    elif item['kind'] == 'fedora':
        notes.append('Newest stable Fedora ' + item.get('subvariant', 'Workstation'))
    else:
        notes.append({
            'medicat': 'Full published MediCat 7z; historical publisher SHA256 for 21.12; newer releases require matching strong checksum metadata',
            'freedos': 'Advertised stable FreeDOS ' + item.get('edition', '') + ' publisher ZIP',
            'openbsd': 'Advertised current OpenBSD ' + item.get('architecture', '') + ' ' + item.get('format', '') + ' installer',
            'netbsd': 'Advertised latest formal NetBSD ' + item.get('architecture', '') + ' installer',
            'memtest86plus': 'Stable Memtest86+ packaged ISO; preserve publisher ZIP',
            'publisher-image': 'Current advertised publisher image',
            'tails': 'Stable Tails ISO',
            'kali-torrent': 'Stable Kali Everything ISO via existing qBittorrent; publisher SHA256 verified before archive publication',
            'hirens': "Current Hiren's BootCD PE ISO",
            'arch': 'Latest available Arch x86_64 ISO',
            'raspi': 'Newest Raspberry Pi OS release for this architecture/edition',
            'openwrt': 'Stable OpenWrt release, x86-64 BIOS squashfs',
            'opensuse-leap': 'Advertised current Leap release, x86_64 online installer, SHA512',
            'nixos': 'Advertised stable NixOS minimal x86_64 ISO; immutable release URL',
            'pop-os': 'Advertised stable Pop!_OS amd64 ' + item.get('channel', '') + ' edition',
            'zorin': 'Current Zorin OS Core 64-bit; exact-version publisher SHA256',
        }.get(item['kind'], 'Newest matching stable release'))
    if item.get('family_description'):
        notes.append(item['family_description'])
    if item.get('maturity'):
        notes.append('Official ' + item['maturity'] + ' release; experimental')
    if item.get('pattern'):
        notes.append('`' + item['pattern'] + '`')
    metadata = item.get('metadata_file', 'latest.json')
    if metadata != 'latest.json':
        notes.append('Pointer: `' + metadata + '`')
    return '; '.join(notes)


def cell(value):
    return value.replace('|', '&#124;').replace('\r', ' ').replace('\n', ' ')


def render(catalog):
    automatic = sum(item['kind'] != 'manual' for item in catalog)
    families = automatic_os_families(catalog)
    lines = [
        '# Catalog targets', '',
        'Generated from `catalog.json` with `python generate_catalog.py`. Edit the JSON and regenerate this file.', '',
        f'{automatic} automatic targets and {len(catalog) - automatic} manual entries. '
        'Paths are relative to `Operating-Systems`. All versions remain together per product/edition/device.', '',
        'Automatic targets are selections, not guaranteed new downloads: verified existing files are reused. '
        'Manual entries are informational and are not updated automatically. '
        'Release-series settings and the no-deletion policy are explained in [README.md](README.md#release-series-and-retention).', '',
        f'**{len(families)} automatically managed OS products/distributions**, excluding tools and manual-only entries. '
        'Architecture, release-series and media-format variants count once: ' + ', '.join('`' + name + '`' for name in families) + '.', '',
        '| ID | Mode | Cadence | Destination | Source and selection |',
        '| --- | --- | --- | --- | --- |',
    ]
    for item in catalog:
        url = item.get('url')
        if not url and item.get('repo'):
            url = 'https://github.com/' + item['repo'] + '/releases'
        if not url and item.get('project'):
            url = 'https://sourceforge.net/projects/' + item['project'] + '/files/' + item['folder'] + '/'
        if not url:
            raise ValueError('Missing publisher URL for ' + item['id'])
        mode = 'manual' if item['kind'] == 'manual' else 'automatic'
        source = f'[Publisher]({url}): {selection(item)}'
        lines.append('| ' + ' | '.join(cell(value) for value in [
            '`' + item['id'] + '`', mode, item.get('cadence', 'monthly') if mode == 'automatic' else 'manual', '`' + item['path'] + '`', source,
        ]) + ' |')
    return '\n'.join(lines) + '\n'


def main():
    catalog = json.loads((BASE / 'catalog.json').read_text(encoding='utf-8'))
    destination = BASE / 'CATALOG.md'
    newline = '\r\n' if destination.exists() and b'\r\n' in destination.read_bytes() else '\n'
    destination.write_bytes(render(catalog).replace('\n', newline).encode('utf-8'))


if __name__ == '__main__':
    main()
