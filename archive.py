"""Maintain a collection of installation media using publisher metadata (Python 3.11+)."""
import argparse
import contextlib
import datetime as dt
from functools import lru_cache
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


def resolve(item):
    kind = item['kind']
    algorithm = item.get('algorithm', 'sha256')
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
                    and r.get('subvariant') == 'Workstation' and r['link'].endswith('.iso')]
        release = max(releases, key=lambda r: natural(r['version']))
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
        return resolve(dict(item, kind='sums', url=base))
    if kind == 'sourceforge':
        listing = fetch(f"https://sourceforge.net/projects/{item['project']}/files/{item['folder']}/")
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


def retain_old(root, item, path):
    """Preserve superseded bytes, including fixed filenames, without overwriting history."""
    relative = path.parent.relative_to(root.resolve())
    folder = safe_child(root, Path('Legacy') / relative)
    folder.mkdir(parents=True, exist_ok=True)
    dest = safe_child(folder, path.name)
    if dest.exists():
        folder = safe_child(folder, digest_file(path, 'sha256')[:16])
        folder.mkdir(parents=True, exist_ok=True)
        dest = safe_child(folder, path.name)
    if dest.exists():
        # Preserve duplicate copies too; never silently discard a user's file.
        dest = dest.with_name(dest.name + '.' + str(time.time_ns()))
    path.rename(dest)


def retire_superseded(root, item, keep):
    folder = target_folder(root, item)
    for path in folder.iterdir():
        if path.is_file() and path.name != keep and path.suffix.lower() in {'.iso', '.img', '.xz', '.gz', '.bz2', '.zip', '.7z'}:
            retain_old(root, item, path)


def sync_item(root, item, resolved):
    root = root.resolve()
    url, name, algorithm, expected = resolved
    if not re.fullmatch(r'[a-fA-F0-9]{' + str(hashlib.new(algorithm).digest_size * 2) + '}', expected):
        raise ValueError('Invalid publisher digest')
    if Path(name).name != name or '\\' in name:
        raise ValueError('Invalid publisher filename')
    folder = target_folder(root, item)
    folder.mkdir(parents=True, exist_ok=True)
    dest = safe_child(folder, name)
    metadata = {'file': name, 'url': url, algorithm: expected,
                'checked_at': dt.datetime.now(dt.timezone.utc).isoformat()}
    if dest.exists() and digest_file(dest, algorithm) == expected:
        atomic_json(folder / 'latest.json', metadata)
        retire_superseded(root, item, name)
        return 'verified existing'
    part = dest.with_name(dest.name + '.part')
    with request(url) as response:
        size = int(response.headers.get('Content-Length', 0))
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
            if dest.exists():
                retain_old(root, item, dest)
            part.replace(dest)
        finally:
            part.unlink(missing_ok=True)
    atomic_json(folder / 'latest.json', metadata)
    retire_superseded(root, item, name)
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
    selected = [x for x in catalog if not args.only or x['id'] in args.only]
    if args.only and set(args.only) - {x['id'] for x in catalog}:
        raise ValueError('Unknown --only ID')
    rows = []
    for item in selected:
        row = {'id': item['id']}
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
        except Exception as exc:
            row.update(status='error', error=str(exc))
        rows.append(row)
        print(json.dumps(row), flush=True)
    if args.command == 'sync':
        atomic_json(Path(args.root) / 'update-report.json', rows)
    return int(any(x['status'] == 'error' for x in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check', 'sync', 'daemon', 'inventory'])
    parser.add_argument('--root', default=os.environ.get('ARCHIVE_ROOT', str(BASE.parent.parent / 'Operating-Systems')))
    parser.add_argument('--catalog', default=str(BASE / 'catalog.json'))
    parser.add_argument('--only', nargs='+')
    args = parser.parse_args()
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
            now = dt.datetime.now(dt.timezone.utc)
            marker = root / '.os-archive-month'
            month = now.strftime('%Y-%m')
            if not marker.exists() or marker.read_text() != month:
                result = run(args)
                if not result:
                    marker.write_text(month)
                # Failed sources are retried daily; completed images are verified/reused.
            time.sleep(86400)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
