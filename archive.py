"""Maintain a collection of installation media using publisher metadata (Python 3.11+)."""
import argparse
import contextlib
import datetime as dt
from functools import lru_cache
from html.parser import HTMLParser
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, urlopen

from torrent_client import TorrentPending

BASE = Path(__file__).resolve().parent


def request(url):
    if urlsplit(url).scheme != 'https':
        raise ValueError(f'HTTPS required: {url}')
    try:
        response = urlopen(Request(url, headers={'User-Agent': 'os-archive-tool/1.0'}), timeout=90)
    except OSError as exc:
        raise OSError(f'{url}: {exc}') from exc
    if urlsplit(response.url).scheme != 'https':
        response.close()
        raise ValueError('Insecure redirect')
    return response


@lru_cache(maxsize=128)
def fetch(url):
    with request(url) as response:
        data = response.read(8 * 1024 * 1024 + 1)
        if len(data) > 8 * 1024 * 1024:
            raise ValueError('Metadata exceeds 8 MiB')
        return data.decode('utf-8')


def natural(value):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', value)]


def checksum(text, filename, algorithm):
    length = {'sha256': 64, 'sha512': 128}[algorithm]
    for line in text.splitlines():
        bsd = re.fullmatch(algorithm.upper() + r' \((.+)\) = ([a-fA-F0-9]{' + str(length) + r'})', line.strip())
        if bsd and bsd[1] == filename:
            return bsd[2].lower()
        match = re.fullmatch(r'([a-fA-F0-9]{' + str(length) + r'})\s+\*?(.+)', line.strip())
        if match and match[2].removeprefix('./') == filename:
            return match[1].lower()
    raise ValueError(f'No {algorithm} checksum for {filename}')


class PublisherPage(HTMLParser):
    """Read publisher links/text, including unquoted and scheme-relative hrefs."""
    def __init__(self, page, base):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.links = []
        self.text = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            for key, value in attrs:
                if key == 'href' and value:
                    self.links.append(urljoin(self.base, value))

    def handle_data(self, data):
        self.text.append(data)


def resolve(item):
    kind = item['kind']
    algorithm = item.get('algorithm', 'sha256')
    if kind == 'medicat':
        # Read release declarations as metadata; never run the publisher installer.
        source = fetch(item['url'])
        table = re.search(r'kMediCatReleases\[\]\s*=\s*\{(.*?)\n\};', source, re.S)
        if not table:
            raise ValueError('Missing MediCat release table')
        releases = []
        for block in re.findall(r'\{([^{}]+)\}', table[1]):
            fields = re.findall(r'L"([^"\n]*)"', block)
            if len(fields) != 8:
                raise ValueError('Unexpected MediCat release metadata layout')
            version, name, primary, mirror, torrent, magnet, drive, mega = fields
            if not any((primary, mirror, torrent, magnet, drive, mega)):
                continue  # An unpublished placeholder is not a release.
            if not re.fullmatch(r'[0-9]+\.[0-9]+', version) or name != f'MediCat.USB.v{version}.7z':
                raise ValueError('Unexpected MediCat release filename')
            releases.append((version, name, mirror or primary))
        if not releases:
            raise ValueError('No published MediCat toolkit release')
        version, name, url = max(releases, key=lambda row: natural(row[0]))
        sums = fetch(item['checksum_url'])
        hashes = re.findall(r"^sha256hash=['\"]([a-fA-F0-9]{64})['\"]\s*$", sums, re.M)
        # The historical publisher checksum applies only to its exact archive.
        if len(hashes) != 1 or f"location='{name}'" not in sums:
            raise ValueError(f'No publisher SHA256 for MediCat {version}; retain older bundles and update checksum metadata')
        allowed = ('https://files.dog/OD%20Rips/MediCat/', 'https://files.medicatusb.com/files/')
        if not url.startswith(allowed) or url.rsplit('/', 1)[-1] != name:
            raise ValueError('Unexpected MediCat download mirror')
        return url, name, 'sha256', hashes[0].lower()
    if kind == 'grml':
        page = PublisherPage(fetch(item['url']), item['url'])
        images = [(u, re.fullmatch(r'https://download\.grml\.org/grml-full-([0-9]{4}\.[0-9]{2})-amd64\.iso', u)) for u in page.links]
        images = [(u, m[1]) for u, m in images if m]
        if not images:
            raise ValueError('No advertised stable Grml full amd64 ISO')
        url, version = max(images, key=lambda pair: natural(pair[1]))
        sums_url = 'https://ftp-master.grml.org/SHA256SUMS-' + version
        if sums_url not in page.links:
            raise ValueError('No matching publisher-linked Grml checksum manifest')
        name = url.rsplit('/', 1)[1]
        return url, name, 'sha256', checksum(fetch(sums_url), name, 'sha256')
    if kind == 'publisher-image':
        page = PublisherPage(fetch(item['url']), item['url'])
        base = item['mirror_base']
        if urlsplit(base).scheme != 'https':
            raise ValueError('HTTPS required for publisher image base')
        links = [u.removesuffix('/download') if item.get('sourceforge_links') else u for u in page.links]
        urls = sorted(set(u for u in links if u.startswith(base)
                          and re.fullmatch(item['pattern'], u[len(base):])))
        if urls and item.get('version_group'):
            group = item['version_group']
            newest = max(natural(re.fullmatch(item['pattern'], u[len(base):])[group]) for u in urls)
            urls = [u for u in urls if natural(re.fullmatch(item['pattern'], u[len(base):])[group]) == newest]
        if len(urls) != 1:
            raise ValueError('Expected one advertised publisher image')
        url = urls[0]
        if item.get('download_base'):
            mirror = item['download_base']
            if urlsplit(mirror).scheme != 'https':
                raise ValueError('HTTPS required for download mirror')
            url = mirror + url[len(base):]
        name = url.rsplit('/', 1)[1]
        if item.get('checksum_suffix'):
            sums = fetch(url + item['checksum_suffix'])
        elif item.get('checksum_source') == 'page':
            sums = '\n'.join(page.text)
        else:
            raise ValueError('Publisher image requires checksum metadata')
        checksum_name = item.get('checksum_name_format', '{name}').format(name=name, parent=urlsplit(url).path.rsplit('/', 2)[-2])
        return url, name, algorithm, checksum(sums, checksum_name, algorithm)
    if kind == 'freedos':
        edition = item['edition']
        if edition not in ('LiveCD', 'FullUSB', 'LiteUSB', 'LegacyCD', 'FloppyEdition', 'BonusCD'):
            raise ValueError('Unknown FreeDOS edition')
        links = re.findall(r'href="(https://download\.freedos\.org/([0-9.]+)/FD[0-9]+-' + edition + r'\.zip)"', fetch(item['url']))
        if not links:
            raise ValueError('No advertised stable FreeDOS edition')
        url, version = max(links, key=lambda x: natural(x[1]))
        name = url.rsplit('/', 1)[1]
        return url, name, 'sha256', checksum(fetch(item['sums_url']), name, 'sha256')
    if kind == 'openbsd':
        match = re.search(r'The current release is\s*<a[^>]*>OpenBSD ([0-9.]+)</a>', fetch(item['url']))
        if not match:
            raise ValueError('No advertised current OpenBSD release')
        version = match[1]
        base = f"https://cdn.openbsd.org/pub/OpenBSD/{version}/{item['architecture']}/"
        name = 'install' + version.replace('.', '') + '.' + item['format']
        return base + name, name, 'sha256', checksum(fetch(base + 'SHA256'), name, 'sha256')
    if kind == 'netbsd':
        match = re.search(r'The latest formal release is\s*<a[^>]*>NetBSD\s+([0-9.]+)</a>', fetch(item['url']))
        if not match:
            raise ValueError('No advertised formal NetBSD release')
        version = match[1]
        base = f'https://cdn.netbsd.org/pub/NetBSD/images/{version}/'
        name = 'NetBSD-' + version + '-' + item['architecture'] + item['image_suffix']
        return base + name, name, 'sha512', checksum(fetch(base + 'SHA512'), name, 'sha512')
    if kind == 'memtest86plus':
        versions = re.findall(r'href="/download/v([0-9.]+)/sha256sum\.txt"', fetch(item['url']))
        if not versions:
            raise ValueError('No advertised stable Memtest86+ checksums')
        version = max(versions, key=natural)
        name = item['filename'].format(version=version)
        relative = 'v' + version + '/' + name
        base = 'https://www.memtest.org/download/'
        return base + relative, name, 'sha256', checksum(fetch(base + 'v' + version + '/sha256sum.txt'), relative, 'sha256')
    if kind == 'kali-torrent':
        import torrent_client
        url, name, algorithm, digest = resolve(dict(item, kind='sums'))
        url += '.torrent'
        with request(url) as response:
            data = response.read(torrent_client.MAX_TORRENT_BYTES + 1)
        torrent_client.inspect_torrent(data, name)
        return url, name, algorithm, digest
    if kind == 'pop-os':
        channel = item['channel']
        if channel not in ('generic', 'nvidia'):
            raise ValueError('Unsupported Pop!_OS channel')
        versions = re.findall(r"fetchRelease\('([0-9]+\.[0-9]+)', '" + channel + r"', 'amd64'\)", fetch(item['url']))
        if not versions:
            raise ValueError('No advertised stable Pop!_OS amd64 release')
        version = max(versions, key=natural)
        image = json.loads(fetch(f'https://api.pop-os.org/builds/{version}/{channel}?arch=amd64'))
        url = image['url']
        if (image.get('version') != version or image.get('channel') != channel
                or not re.fullmatch(r'https://iso\.pop-os\.org/' + re.escape(version) + '/amd64/' + channel
                                    + r'/[0-9]+/pop-os_' + re.escape(version) + '_amd64_' + channel + r'_[0-9]+\.iso', url)
                or not re.fullmatch(r'[a-fA-F0-9]{64}', image.get('sha_sum', ''))):
            raise ValueError('Pop!_OS edition, URL or checksum mismatch')
        return url, url.rsplit('/', 1)[1], 'sha256', image['sha_sum'].lower()
    if kind == 'publisher-mirror':
        # Select only a release actually linked by the official download page.
        urls = [html.unescape(u) for u in re.findall(r'href=["\']([^"\']+)', fetch(item['url']))]
        urls = sorted(set(u for u in urls if u.startswith(item['mirror_base'])
                          and re.fullmatch(item['pattern'], u[len(item['mirror_base']):])))
        if len(urls) != 1:
            raise ValueError('Expected one current publisher-linked mirror image')
        url = urls[0]
        name = url.rsplit('/', 1)[1]
        return url, name, algorithm, checksum(fetch(url + item['checksum_suffix']), name, algorithm)
    if kind == 'zorin':
        paths = re.findall(r'href="(/os/download/[0-9]+/core/)"', fetch(item['url']))
        if not paths:
            raise ValueError('No current Zorin Core download page')
        page = fetch(urljoin(item['url'], max(paths, key=natural)))
        mirror = item.get('mirror_base', 'https://mirrors.edge.kernel.org/zorinos-isos/')
        if urlsplit(mirror).scheme != 'https':
            raise ValueError('HTTPS required for Zorin mirror')
        urls = sorted(set(u for u in re.findall(r'href="([^" ]+\.iso)"', page)
                          if re.fullmatch(re.escape(mirror) + r'[0-9]+/Zorin-OS-[0-9.]+-Core-64-bit\.iso', u)))
        if len(urls) != 1:
            raise ValueError('Expected one publisher-linked Zorin Core mirror image')
        url = urls[0]
        name = url.rsplit('/', 1)[1]
        version = re.fullmatch(r'Zorin-OS-([0-9.]+)-Core-64-bit\.iso', name)[1]
        digest = re.search(r'<strong>Zorin OS ' + re.escape(version)
                           + r' Core 64-bit:</strong>\s*<code>([a-fA-F0-9]{64})</code>', fetch(item['sums_url']))
        if not digest:
            raise ValueError('No exact-version Zorin Core SHA256 checksum')
        return url, name, 'sha256', digest[1].lower()
    if kind == 'debian':
        series = str(item.get('release_series', 'latest'))
        if series != 'latest' and not re.fullmatch(r'[1-9][0-9]*', series):
            raise ValueError('Debian release_series must be a major number or latest')
        current = dict(item, kind='sums')
        if series == 'latest':
            return resolve(current)
        # Current media may be newer than the last retained archive directory.
        current['pattern'] = item['pattern'].replace('[0-9.]+', re.escape(series) + r'\.[0-9.]+')
        sums = fetch(urljoin(item['url'], item['sums']))
        if any(re.fullmatch(current['pattern'], line.split()[-1]) for line in sums.splitlines() if line.split()):
            return resolve(current)
        archive_url = 'https://cdimage.debian.org/cdimage/archive/'
        versions = re.findall(r'href="(' + re.escape(series) + r'\.[0-9.]+)/"', fetch(archive_url))
        if not versions:
            raise ValueError(f'No Debian {series} release found')
        media_path = urlsplit(item['url']).path.split('/current/', 1)[1]
        base = urljoin(archive_url, max(versions, key=natural) + '/' + media_path)
        return resolve(dict(current, url=base))
    if kind == 'opensuse-leap':
        # Follow the publisher's current-release landing page, not staged directories.
        versions = set(re.findall(r'content="0; url=/leap/(\d+\.\d+)/"', fetch(item['url'])))
        if len(versions) != 1:
            raise ValueError('Expected one current openSUSE Leap release')
        version = versions.pop()
        return resolve(dict(item, kind='directory',
                            url=f'https://download.opensuse.org/distribution/leap/{version}/offline/',
                            pattern=rf'Leap-{re.escape(version)}-online-installer-x86_64-Build[0-9.]+\.install\.iso'))
    if kind == 'nixos':
        # Only stable channels actually advertised on the official download page.
        links = set(re.findall(r'href="(https://channels\.nixos\.org/nixos-\d+\.\d+/latest-nixos-minimal-x86_64-linux\.iso\.sha256)"', fetch(item['url'])))
        if not links:
            raise ValueError('No stable NixOS minimal x86_64 checksum link found')
        with request(max(links, key=natural)) as response:
            # Pin the ISO to the immutable release that supplied its checksum.
            sums_url = response.url
            data = response.read(4097)
        if len(data) > 4096:
            raise ValueError('NixOS checksum exceeds 4 KiB')
        if not re.fullmatch(r'https://releases\.nixos\.org/nixos/\d+\.\d+/nixos-[0-9.]+\.[a-f0-9]+/nixos-minimal-[0-9.]+\.[a-f0-9]+-x86_64-linux\.iso\.sha256', sums_url):
            raise ValueError('Unexpected NixOS immutable checksum URL')
        url = sums_url.removesuffix('.sha256')
        name = url.rsplit('/', 1)[1]
        return url, name, 'sha256', checksum(data.decode('utf-8'), name, 'sha256')
    if kind == 'publisher-sums':
        sums = fetch(item['url'])
        names = [line.split()[-1] for line in sums.splitlines() if line.split()]
        names = [name for name in names if re.fullmatch(item['pattern'], name)]
        name = max(names, key=natural)
        version = re.fullmatch(item['pattern'], name)['version']
        base = item['download_base'].format(version=version)
        return base + name, name, algorithm, checksum(sums, name, algorithm)
    if kind == 'tails':
        metadata = json.loads(fetch(item['url']))
        files = [f for release in metadata['installations'] for route in release['installation-paths']
                 if route['type'] == 'iso' for f in route['target-files']]
        if len(files) != 1:
            raise ValueError('Expected one stable Tails ISO')
        image = files[0]
        return image['url'], image['url'].split('/')[-1], 'sha256', image['sha256']
    if kind == 'hirens':
        page = fetch(item['url'])
        digest = re.search(r'ISO SHA-256</strong></td>\s*<td[^>]*>([a-fA-F0-9]{64})</td>', page)
        url = re.search(r'href="(https://www.hirensbootcd.org/files/HBCD_PE_x64.iso)"', page)
        if not digest or not url:
            raise ValueError('Hiren download page format changed')
        return url[1], 'HBCD_PE_x64.iso', 'sha256', digest[1]
    if kind == 'deepin':
        urls = re.findall(r'https://cdimage.deepin.com/releases/[0-9.]+/amd64/SHA256SUMS', fetch(item['url']))
        url = max(urls, key=natural)
        return resolve(dict(item, kind='sums', url=url.rsplit('/', 1)[0] + '/', sums='SHA256SUMS'))
    if kind == 'arch':
        releases = json.loads(fetch(item['url']))['releases']
        release = max((r for r in releases if r['available']), key=lambda r: natural(r['version']))
        name = f"archlinux-{release['version']}-x86_64.iso"
        return 'https://geo.mirror.pkgbuild.com/iso/' + release['version'] + '/' + name, name, 'sha256', release['sha256_sum']
    if kind == 'fedora':
        releases = json.loads(fetch(item['url']))
        releases = [r for r in releases if r['version'].isdigit() and r['arch'] == 'x86_64'
                    and r.get('subvariant') == item.get('subvariant', 'Workstation')
                    and r['link'].endswith('.iso')
                    and re.fullmatch(item.get('pattern', r'.*\.iso'), r['link'].rsplit('/', 1)[1])]
        version = max(releases, key=lambda r: natural(r['version']))['version']
        releases = [r for r in releases if r['version'] == version]
        if len(releases) != 1:
            raise ValueError('Expected one exact Fedora edition/installer')
        release = releases[0]
        return release['link'], release['link'].split('/')[-1], 'sha256', release['sha256']
    if kind == 'libreelec':
        metadata = json.loads(fetch(item['url']))
        images = []
        for channel, data in metadata.items():
            if not re.fullmatch(r'LibreELEC-\d+\.\d+', channel):
                continue
            for project, info in data['project'].items():
                if project != item['project']:
                    continue
                for release in info['releases'].values():
                    image = release.get('image', {})
                    # LibreELEC stages beta 12.95.x under the future 13.0 channel.
                    version = re.search(r'-(\d+\.\d+)\.\d+\.img', image.get('name', ''))
                    if (version and channel == 'LibreELEC-' + version[1]
                            and re.fullmatch(item['pattern'], image.get('name', ''))):
                        images.append(image)
        image = max(images, key=lambda x: natural(x['name']))
        return urljoin('https://releases.libreelec.tv/', image.get('subpath', '') + image['name']), image['name'], 'sha256', image['sha256']
    if kind == 'openwrt':
        version = json.loads(fetch(item['url']))['stable_version']
        return resolve(dict(item, kind='sums', url=f'https://downloads.openwrt.org/releases/{version}/targets/x86/64/', sums='sha256sums'))
    if kind == 'freebsd':
        # Release checksums distinguish final releases from directories staged for RCs.
        versions = re.findall(r'href="(\d+\.\d+)/"', fetch(item['url']))
        for version in sorted(versions, key=natural, reverse=True):
            base = urljoin(item['url'], version + '/')
            sums = f'CHECKSUM.SHA256-FreeBSD-{version}-RELEASE-amd64'
            if sums in fetch(base):
                return resolve(dict(item, kind='sums', url=base, sums=sums))
        raise ValueError('No final FreeBSD release found')
    if kind == 'versioned':
        versions = re.findall(r'href="(\d+(?:\.\d+)*(?:-\d+)?)/"', fetch(item['url']))
        base = urljoin(item['url'], max(versions, key=natural) + '/')
        base = urljoin(base, item.get('subdirectory', ''))
        return resolve(dict(item, kind='sums', url=base))
    if kind == 'sourceforge':
        listing = fetch(f"https://sourceforge.net/projects/{item['project']}/files/{item['folder']}/")
        if item.get('flat'):
            names = [n for n in re.findall(r'title="([^"]+)"', listing) if re.fullmatch(item['pattern'], n)]
            if not names:
                raise ValueError('No matching stable SourceForge image')
            name = max(names, key=natural)
            url = f"https://downloads.sourceforge.net/project/{item['project']}/{item['folder']}/{name}"
            return url, name, algorithm, checksum(fetch(url + item['checksum_suffix']), name, algorithm)
        versions = [v for v in re.findall(r'title="([^"]+)"', listing) if re.fullmatch(r'\d+(?:\.\d+)*(?:-\d+)?', v)]
        version = max(versions, key=natural)
        base = f"https://downloads.sourceforge.net/project/{item['project']}/{item['folder']}/{version}/"
        if item.get('pattern'):
            page = fetch(f"https://sourceforge.net/projects/{item['project']}/files/{item['folder']}/{version}/")
            names = [n for n in re.findall(r'title="([^"]+)"', page) if re.fullmatch(item['pattern'], n)]
            name = max(names, key=natural)
            sums = fetch(base + name + item['checksum_suffix'])
            return base + name, name, algorithm, checksum(sums, name, algorithm)
        if item.get('filename'):
            name = item['filename'].format(version=version)
            sums = fetch(item['sums_url']) if item.get('sums_url') else fetch(base + name + item['checksum_suffix'])
            return base + name, name, algorithm, checksum(sums, name, algorithm)
        return resolve(dict(item, kind='sums', url=base))
    if kind == 'raspi':
        base = item['url']
        folders = re.findall(r'href="([^"/]+/?)"', fetch(base))
        folders = [x for x in folders if re.fullmatch(r'raspios[^/]*-\d{4}-\d{2}-\d{2}/', x)]
        base = urljoin(base, max(folders, key=natural))
        return resolve(dict(item, kind='directory', url=base, pattern=r'.*\.img\.xz'))
    if kind == 'github':
        release = json.loads(fetch('https://api.github.com/repos/' + item['repo'] + '/releases/latest'))
        assets = [a for a in release['assets'] if re.fullmatch(item['pattern'], a['name'])]
        if len(assets) != 1:
            raise ValueError(f'Expected one release asset, got {len(assets)}')
        asset = assets[0]
        digest = asset.get('digest') or ''
        if not digest.startswith('sha256:'):
            raise ValueError('GitHub release has no SHA256 digest; needs publisher checksum support')
        return asset['browser_download_url'], asset['name'], 'sha256', digest.split(':')[1]
    base = item['url']
    if kind == 'ubuntu':
        versions = re.findall(r'href="(\d+\.\d+(?:\.\d+)*)/"', fetch(base))
        # Follow the newest even-year April LTS, including point releases.
        versions = [v for v in versions if int(v.split('.')[0]) % 2 == 0 and v.split('.')[1] == '04']
        # Group point releases by LTS series before selecting its newest image.
        series = sorted({'.'.join(v.split('.')[:2]) for v in versions}, key=natural, reverse=True)
        offset = item.get('lts_offset', 0)
        if type(offset) is not int or offset < 0 or offset >= len(series):
            raise ValueError('Ubuntu lts_offset has no matching LTS series')
        versions = [v for v in versions if '.'.join(v.split('.')[:2]) == series[offset]]
        base = urljoin(base, max(versions, key=natural) + '/')
    if kind in ('sums', 'ubuntu'):
        sums = fetch(urljoin(base, item['sums']))
        names = []
        for line in sums.splitlines():
            bsd = re.match(r'SHA(?:256|512) \((.+)\) = ', line)
            if bsd:
                names.append(bsd[1])
            elif line.split():
                names.append(line.split()[-1].lstrip('*').removeprefix('./'))
    elif kind == 'directory':
        names = [unquote(html.unescape(x)).removeprefix('./') for x in re.findall(r'href=[\"\']([^\"\']+)', fetch(base))]
    else:
        raise ValueError(f'Unknown resolver: {kind}')
    names = [n for n in names if re.fullmatch(item['pattern'], n)]
    if not names:
        raise ValueError('No matching stable image found')
    filename = max(names, key=natural)
    url = urljoin(base, filename)
    if kind == 'directory':
        sums = fetch(url + item.get('checksum_suffix', '.sha256'))
    return url, filename, algorithm, checksum(sums, filename, algorithm)


def safe_child(root, relative):
    result = (root / relative).resolve()
    if not result.is_relative_to(root.resolve()) or result == root.resolve():
        raise ValueError(f'Path escapes archive: {relative}')
    return result


def digest_file(path, algorithm):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def atomic_json(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def target_folder(root, item):
    return safe_child(root, item.get('path', 'Current/' + item['id']))


def versioned_path(folder, name, digest):
    """Disambiguate changed publisher bytes without moving an existing path."""
    original = Path(name)
    return safe_child(folder, original.stem + '-' + digest[:16] + original.suffix)


def sync_item(root, item, resolved):
    root = root.resolve()
    url, name, algorithm, expected = resolved
    if not re.fullmatch(r'[a-fA-F0-9]{' + str(hashlib.new(algorithm).digest_size * 2) + '}', expected):
        raise ValueError('Invalid publisher digest')
    if Path(name).name != name or '\\' in name:
        raise ValueError('Invalid publisher filename')
    folder = target_folder(root, item)
    folder.mkdir(parents=True, exist_ok=True)
    metadata_path = safe_child(folder, item.get('metadata_file', 'latest.json'))
    dest = safe_child(folder, name)
    existing_digest = digest_file(dest, algorithm) if dest.exists() else None
    if existing_digest is not None and existing_digest != expected:
        # A fixed publisher name may now identify different media. Keep the
        # original path untouched and publish the new bytes alongside it.
        dest = versioned_path(folder, name, expected)
        name = dest.name
        existing_digest = digest_file(dest, algorithm) if dest.exists() else None
        if existing_digest is not None and existing_digest != expected:
            raise ValueError(f'Conflicting content at {dest}; refusing overwrite')
    metadata = {'file': name, 'url': url, algorithm: expected,
                'checked_at': dt.datetime.now(dt.timezone.utc).isoformat()}
    if item.get('maturity'):
        metadata['maturity'] = item['maturity']
    if existing_digest == expected:
        atomic_json(metadata_path, metadata)
        return 'verified existing'
    part = dest.with_name(dest.name + '.part')
    if item.get('kind') == 'kali-torrent':
        import torrent_client
        with request(url) as response:
            data = response.read(torrent_client.MAX_TORRENT_BYTES + 1)
        source = torrent_client.wait_for_image(data, resolved[1])
        response = source.open('rb')
        size = source.stat().st_size
    else:
        response = request(url)
        size = int(response.headers.get('Content-Length', 0))
    with response:
        if size and shutil.disk_usage(folder).free < size + 512 * 1024 * 1024:
            raise OSError('Insufficient disk space (512 MiB reserve)')
        digest = hashlib.new(algorithm)
        total = 0
        try:
            with part.open('wb') as output:
                while chunk := response.read(1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
                    total += len(chunk)
            if (size and total != size) or digest.hexdigest() != expected:
                raise ValueError('Download length or checksum mismatch')
            part.replace(dest)
        finally:
            part.unlink(missing_ok=True)
    atomic_json(metadata_path, metadata)
    return 'downloaded and verified'


@contextlib.contextmanager
def lock(root):
    path = root / '.os-archive.lock'
    # Kernel releases the lock even after a crash or container termination.
    with path.open('a+b') as stream:
        if os.name == 'nt':
            import msvcrt
            stream.write(b'0')
            stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def run(args):
    fetch.cache_clear()
    catalog = json.loads(Path(args.catalog).read_text(encoding='utf-8'))
    selected = [x for x in catalog if (not args.only or x['id'] in args.only)
                and (not getattr(args, 'tools', False) or x.get('cadence') == 'weekly')]
    if getattr(args, 'tools', False) and not selected:
        raise ValueError('No weekly tool targets selected')
    if args.only and set(args.only) - {x['id'] for x in catalog}:
        raise ValueError('Unknown --only ID')
    rows = []
    for item in selected:
        row = {'id': item['id']}
        if item.get('maturity'):
            row['maturity'] = item['maturity']
        if item.get('path'):
            row['path'] = item['path']
        try:
            if item['kind'] == 'manual':
                row.update(status='manual', reason=item['reason'], url=item['url'])
            else:
                resolved = resolve(item)
                row.update(status='available', file=resolved[1], url=resolved[0])
                if args.command == 'sync':
                    row['status'] = sync_item(Path(args.root), item, resolved)
        except TorrentPending as exc:
            row.update(status='pending', reason=str(exc))
        except Exception as exc:
            row.update(status='error', error=str(exc))
        rows.append(row)
        print(json.dumps(row), flush=True)
    if args.command == 'sync':
        report = getattr(args, 'report_name', 'tools-update-report.json' if getattr(args, 'tools', False) else 'update-report.json')
        atomic_json(safe_child(Path(args.root).resolve(), report), rows)
    return int(any(x['status'] in ('error', 'pending') for x in rows))


def daemon_cycle(args, now=None):
    """One daily scheduling decision; the caller owns the single archive lock."""
    now = now or dt.datetime.now(dt.timezone.utc)
    root = Path(args.root)
    catalog = json.loads(Path(args.catalog).read_text(encoding='utf-8'))
    weekly_ids = [x['id'] for x in catalog if x.get('cadence') == 'weekly'
                  and x['kind'] != 'manual' and (not args.only or x['id'] in args.only)]
    month = now.strftime('%Y-%m')
    week = now.strftime('%G-W%V')
    marker = root / '.os-archive-month'
    tools_marker = root / '.os-archive-tools-week'
    if not marker.exists() or marker.read_text() != month:
        print(json.dumps({'event': 'pass-start', 'schedule': 'monthly', 'period': month}), flush=True)
        result = run(args)
        if not result:
            marker.write_text(month)
            if weekly_ids:
                tools_marker.write_text(week)
        print(json.dumps({'event': 'pass-finished', 'schedule': 'monthly', 'successful': not bool(result)}), flush=True)
        # This full pass already attempted tools, including when another source failed.
        return result
    if weekly_ids and (not tools_marker.exists() or tools_marker.read_text() != week):
        tools_args = argparse.Namespace(**vars(args))
        tools_args.only = weekly_ids
        tools_args.report_name = 'tools-update-report.json'
        print(json.dumps({'event': 'pass-start', 'schedule': 'weekly-tools', 'period': week, 'targets': len(weekly_ids)}), flush=True)
        result = run(tools_args)
        if not result:
            tools_marker.write_text(week)
        print(json.dumps({'event': 'pass-finished', 'schedule': 'weekly-tools', 'successful': not bool(result)}), flush=True)
        return result
    print(json.dumps({'event': 'schedule-idle', 'month': month, 'tools_week': week}), flush=True)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check', 'sync', 'daemon', 'inventory'])
    parser.add_argument('--root', default=os.environ.get('ARCHIVE_ROOT', str(BASE.parent.parent / 'Operating-Systems')))
    parser.add_argument('--catalog', default=str(BASE / 'catalog.json'))
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--only', nargs='+')
    selection.add_argument('--tools', action='store_true', help='Check/sync only weekly tool targets; write the separate tools report')
    args = parser.parse_args()
    if args.tools and args.command not in ('check', 'sync'):
        parser.error('--tools is for one-shot check/sync; the daemon schedules tools itself')
    if args.command == 'inventory':
        root = Path(args.root)
        for path in sorted(root.rglob('*')):
            if path.is_file():
                print(json.dumps({'path': path.relative_to(root).as_posix(), 'bytes': path.stat().st_size}))
        return 0
    if args.command == 'check':
        return run(args)
    root = Path(args.root)
    root.mkdir(parents=True, exist_ok=True)
    with lock(root):
        if args.command == 'sync':
            return run(args)
        args.command = 'sync'
        while True:
            daemon_cycle(args)
            # Failed/pending passes retry daily; successful tool passes recur weekly.
            time.sleep(86400)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
