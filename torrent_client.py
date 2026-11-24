"""Narrow qBittorrent handoff for publisher-verified, single-file OS torrents."""
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path, PurePosixPath
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPCookieProcessor

MAX_TORRENT_BYTES = 8 * 1024 * 1024
TAG = 'os-archive-tool'


class TorrentPending(TimeoutError):
    """The external download continues; archive verification is not complete."""


def inspect_torrent(data, expected_name):
    """Reject bundles/paths and hash the exact bencoded v1 info dictionary."""
    if len(data) > MAX_TORRENT_BYTES:
        raise ValueError('Torrent metadata exceeds 8 MiB')
    position = 0
    info_bytes = None

    def parse(depth=0):
        nonlocal position, info_bytes
        if depth > 32 or position >= len(data):
            raise ValueError('Invalid torrent metadata')
        token = data[position:position + 1]
        if token == b'i':
            end = data.index(b'e', position)
            raw = data[position + 1:end]
            number = int(raw)
            if str(number).encode() != raw:
                raise ValueError('Noncanonical torrent integer')
            position = end + 1
            return number
        if token in (b'l', b'd'):
            position += 1
            result = [] if token == b'l' else {}
            previous = None
            while data[position:position + 1] != b'e':
                if token == b'l':
                    result.append(parse(depth + 1))
                else:
                    key = parse(depth + 1)
                    if not isinstance(key, bytes) or (previous is not None and key <= previous):
                        raise ValueError('Invalid torrent dictionary key')
                    previous = key
                    start = position
                    result[key] = parse(depth + 1)
                    if depth == 0 and key == b'info':
                        info_bytes = data[start:position]
            position += 1
            return result
        colon = data.index(b':', position)
        raw = data[position:colon]
        length = int(raw)
        if length < 0 or str(length).encode() != raw or colon + 1 + length > len(data):
            raise ValueError('Invalid torrent string')
        position = colon + 1 + length
        return data[colon + 1:position]

    metadata = parse()
    if position != len(data) or not isinstance(metadata, dict):
        raise ValueError('Invalid torrent envelope')
    info = metadata.get(b'info')
    if not isinstance(info, dict) or not info_bytes:
        raise ValueError('Missing torrent info dictionary')
    if (b'files' in info or b'meta version' in info
            or info.get(b'name') != expected_name.encode('utf-8')
            or info.get(b'name.utf-8', expected_name.encode('utf-8')) != expected_name.encode('utf-8')
            or Path(expected_name).name != expected_name or '\\' in expected_name
            or type(info.get(b'length')) is not int or info[b'length'] <= 0
            or type(info.get(b'piece length')) is not int or info[b'piece length'] <= 0
            or not isinstance(info.get(b'pieces'), bytes)
            or len(info[b'pieces']) != 20 * ((info[b'length'] + info[b'piece length'] - 1) // info[b'piece length'])):
        raise ValueError('Expected one exact-name single-file v1 OS image torrent')
    return hashlib.sha1(info_bytes).hexdigest(), info[b'length']


class Client:
    def __init__(self):
        self.base = os.environ.get('QBITTORRENT_URL', '').rstrip('/')
        parsed = urlsplit(self.base)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('Configure QBITTORRENT_URL for the private qBittorrent API')
        self.opener = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        username = os.environ.get('QBITTORRENT_USERNAME')
        password = os.environ.get('QBITTORRENT_PASSWORD')
        if username or password:
            if not username or not password or self.call('auth/login', {'username': username, 'password': password}, raw=True) != b'Ok.':
                raise ValueError('qBittorrent authentication failed')

    def call(self, method, fields=None, raw=False):
        data = urlencode(fields).encode() if fields is not None else None
        req = Request(self.base + '/api/v2/' + method, data=data,
                      headers={'Referer': self.base + '/', 'Content-Type': 'application/x-www-form-urlencoded'})
        with self.opener.open(req, timeout=30) as response:
            body = response.read(MAX_TORRENT_BYTES + 1)
        if len(body) > MAX_TORRENT_BYTES:
            raise ValueError('qBittorrent API response too large')
        return body if raw else json.loads(body)

    def add(self, data, fields, expected_hash):
        boundary = 'os-archive-' + os.urandom(16).hex()
        parts = []
        for name, value in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="torrents"; filename="image.torrent"\r\nContent-Type: application/x-bittorrent\r\n\r\n'.encode() + data + b'\r\n')
        parts.append(f'--{boundary}--\r\n'.encode())
        req = Request(self.base + '/api/v2/torrents/add', data=b''.join(parts),
                      headers={'Referer': self.base + '/', 'Content-Type': 'multipart/form-data; boundary=' + boundary})
        with self.opener.open(req, timeout=30) as response:
            body = response.read(65536).strip()
        if body == b'Ok.':
            return
        # qBittorrent 5.3 returns a structured result instead of the older Ok. body.
        result = json.loads(body)
        if (not isinstance(result, dict) or result.get('success_count') != 1
                or result.get('failure_count') != 0 or result.get('pending_count') != 0
                or result.get('added_torrent_ids') != [expected_hash]):
            raise ValueError('qBittorrent refused the OS image torrent')


def wait_for_image(data, expected_name):
    infohash, length = inspect_torrent(data, expected_name)
    category = os.environ.get('QBITTORRENT_CATEGORY', 'os-archive')
    save_root = os.environ.get('QBITTORRENT_SAVE_PATH', '/downloads/qbit/os-archive').rstrip('/')
    staging = Path(os.environ.get('QBITTORRENT_STAGING_ROOT', '/torrent-staging')).resolve(strict=True)
    if not category or any(c in category for c in '/\\\r\n') or not save_root.startswith('/') or '..' in PurePosixPath(save_root).parts:
        raise ValueError('Invalid qBittorrent category/save path')
    save_path = save_root + '/' + infohash
    source = (staging / infohash / expected_name).resolve()
    if not source.is_relative_to(staging):
        raise ValueError('Torrent source escapes shared staging directory')
    client = Client()
    categories = client.call('torrents/categories')
    if category in categories:
        if categories[category]['savePath'].rstrip('/') != save_root:
            raise ValueError('Existing OS archive category has a different save path')
    else:
        client.call('torrents/createCategory', {'category': category, 'savePath': save_root}, raw=True)
    existing = client.call('torrents/info?' + urlencode({'hashes': infohash}))
    if not existing:
        client.call('torrents/createTags', {'tags': TAG}, raw=True)
        client.add(data, {'category': category, 'tags': TAG, 'savepath': save_path,
                          'autoTMM': 'false', 'skip_checking': 'false', 'contentLayout': 'Original', 'stopped': 'false'}, infohash)
    deadline = time.monotonic() + int(os.environ.get('QBITTORRENT_TIMEOUT_SECONDS', '300'))
    while True:
        rows = client.call('torrents/info?' + urlencode({'hashes': infohash}))
        if rows:
            row = rows[0]
            if (len(rows) != 1 or row.get('hash') != infohash or row.get('category') != category
                    or TAG not in {t.strip() for t in row.get('tags', '').split(',')}
                    or row.get('save_path', '').rstrip('/') != save_path or row.get('name') != expected_name):
                raise ValueError('Refusing to manage a torrent outside this archive handoff')
            if row.get('state') in ('error', 'missingFiles', 'unknown'):
                raise ValueError('qBittorrent reported an OS image download error')
            print(json.dumps({'event': 'torrent-progress', 'file': expected_name,
                              'progress': row.get('progress'), 'downloaded': row.get('downloaded'),
                              'bytes_per_second': row.get('dlspeed'), 'state': row.get('state')}), flush=True)
            if row.get('progress') == 1 and row.get('amount_left') == 0 and row.get('state') in ('uploading', 'stalledUP', 'stoppedUP', 'pausedUP', 'queuedUP', 'forcedUP'):
                files = client.call('torrents/files?' + urlencode({'hash': infohash}))
                if len(files) != 1 or files[0].get('name') != expected_name or files[0].get('size') != length or files[0].get('progress') != 1:
                    raise ValueError('qBittorrent payload does not match the publisher torrent')
                if source.is_symlink() or not source.resolve().is_relative_to(staging) or not source.is_file() or source.stat().st_size != length:
                    raise ValueError('Completed torrent is not present in the shared staging mount')
                return source
        if time.monotonic() >= deadline:
            raise TorrentPending('OS image torrent still downloading in qBittorrent; retained for the next retry')
        time.sleep(30)
