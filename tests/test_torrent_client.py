import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import archive
import torrent_client
from test_archive import Response


def encode(value):
    if isinstance(value, bytes):
        return str(len(value)).encode() + b':' + value
    if isinstance(value, int):
        return b'i' + str(value).encode() + b'e'
    if isinstance(value, list):
        return b'l' + b''.join(encode(x) for x in value) + b'e'
    return b'd' + b''.join(encode(k) + encode(v) for k, v in sorted(value.items())) + b'e'


def metadata(name='sample.iso', length=4, **changes):
    info = {b'length': length, b'name': name.encode(), b'piece length': 1024, b'pieces': b'a' * 20}
    info.update(changes)
    return encode({b'info': info}), hashlib.sha1(encode(info)).hexdigest()


class TorrentTests(unittest.TestCase):
    def test_exact_infohash_and_single_file_length(self):
        data, digest = metadata()
        self.assertEqual(torrent_client.inspect_torrent(data, 'sample.iso'), (digest, 4))

    def test_rejects_unsafe_bundled_mismatched_and_invalid_metadata(self):
        for data, expected in [
            (metadata('other.iso')[0], 'sample.iso'),
            (metadata('../sample.iso')[0], '../sample.iso'),
            (encode({b'info': {b'name': b'sample.iso', b'files': []}}), 'sample.iso'),
            (metadata()[0] + b'trailing', 'sample.iso'),
            (b'd4:infod4:name10:sample.isoe4:infoi1ee', 'sample.iso'),
            (b'l' * 34, 'sample.iso'),
        ]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                torrent_client.inspect_torrent(data, expected)

    def test_add_accepts_legacy_and_exact_structured_success_only(self):
        digest = 'a' * 40
        client = torrent_client.Client.__new__(torrent_client.Client)
        client.base = 'http://qbittorrent:8089'
        client.opener = Mock()
        for body in [b'Ok.', json.dumps({'success_count': 1, 'failure_count': 0, 'pending_count': 0, 'added_torrent_ids': [digest]}).encode()]:
            client.opener.open.return_value = Response(body)
            client.add(b'torrent', {'category': 'os-archive'}, digest)
        bad = {'success_count': 1, 'failure_count': 0, 'pending_count': 0, 'added_torrent_ids': ['b' * 40]}
        client.opener.open.return_value = Response(json.dumps(bad).encode())
        with self.assertRaisesRegex(ValueError, 'refused'):
            client.add(b'torrent', {'category': 'os-archive'}, digest)

    def test_completed_owned_torrent_returns_only_exact_staged_file(self):
        data, digest = metadata()
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / digest / 'sample.iso'
            source.parent.mkdir(); source.write_bytes(b'data')
            row = {'hash': digest, 'category': 'os-archive', 'tags': 'os-archive-tool',
                   'save_path': '/downloads/qbit/os-archive/' + digest, 'name': 'sample.iso',
                   'progress': 1, 'amount_left': 0, 'state': 'stalledUP', 'downloaded': 4}
            client = Mock()
            client.call.side_effect = [
                {'os-archive': {'savePath': '/downloads/qbit/os-archive'}},
                [row], [row], [{'name': 'sample.iso', 'size': 4, 'progress': 1}],
            ]
            with patch.dict(os.environ, {'QBITTORRENT_STAGING_ROOT': tmp}, clear=True), patch('torrent_client.Client', return_value=client):
                self.assertEqual(torrent_client.wait_for_image(data, 'sample.iso'), source)
            client.add.assert_not_called()
            self.assertTrue(all(c.args[0].startswith(('torrents/categories', 'torrents/info?', 'torrents/files?')) for c in client.call.call_args_list))

    def test_never_adopts_or_mutates_an_unrelated_existing_torrent(self):
        data, digest = metadata()
        with tempfile.TemporaryDirectory() as tmp:
            row = {'hash': digest, 'category': 'someone-else', 'tags': '', 'name': 'sample.iso'}
            client = Mock()
            client.call.side_effect = [{'os-archive': {'savePath': '/downloads/qbit/os-archive'}}, [row], [row]]
            with patch.dict(os.environ, {'QBITTORRENT_STAGING_ROOT': tmp}, clear=True), patch('torrent_client.Client', return_value=client):
                with self.assertRaisesRegex(ValueError, 'outside this archive'):
                    torrent_client.wait_for_image(data, 'sample.iso')
            client.add.assert_not_called()
            self.assertFalse(any(c.args[0].startswith(('torrents/delete', 'app/setPreferences')) for c in client.call.call_args_list))

    def test_pending_torrent_keeps_running_and_does_not_skip_other_sources(self):
        import argparse
        import contextlib
        import io
        data, digest = metadata()
        with tempfile.TemporaryDirectory() as tmp:
            row = {'hash': digest, 'category': 'os-archive', 'tags': 'os-archive-tool',
                   'save_path': '/downloads/qbit/os-archive/' + digest, 'name': 'sample.iso',
                   'progress': 0.1, 'amount_left': 3, 'state': 'downloading', 'downloaded': 1}
            client = Mock()
            client.call.side_effect = [{'os-archive': {'savePath': '/downloads/qbit/os-archive'}}, [row], [row]]
            with patch.dict(os.environ, {'QBITTORRENT_STAGING_ROOT': tmp, 'QBITTORRENT_TIMEOUT_SECONDS': '0'}, clear=True), patch('torrent_client.Client', return_value=client):
                with self.assertRaises(torrent_client.TorrentPending):
                    torrent_client.wait_for_image(data, 'sample.iso')
            client.add.assert_not_called()
            path = Path(tmp) / 'catalog.json'
            path.write_text(json.dumps([{'id': 'torrent', 'kind': 'kali-torrent'}, {'id': 'second', 'kind': 'sums'}]))
            args = argparse.Namespace(catalog=str(path), only=None, command='sync', root=tmp)
            with patch('archive.resolve', return_value=('https://example.com/image.iso', 'image.iso', 'sha256', 'a' * 64)), patch('archive.sync_item', side_effect=[torrent_client.TorrentPending('pending'), 'verified existing']), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(archive.run(args), 1)
            self.assertEqual([x['status'] for x in json.loads((Path(tmp) / 'update-report.json').read_text())], ['pending', 'verified existing'])

    def test_staging_symlink_cannot_escape_readonly_root(self):
        data, digest = metadata()
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            (Path(tmp) / digest).symlink_to(outside, target_is_directory=True)
            with patch.dict(os.environ, {'QBITTORRENT_STAGING_ROOT': tmp}, clear=True), self.assertRaisesRegex(ValueError, 'escapes'):
                torrent_client.wait_for_image(data, 'sample.iso')

    def test_torrent_payload_requires_publisher_sha256_before_publication(self):
        payload = b'verified payload'
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as stage:
            source = Path(stage) / 'sample.iso';source.write_bytes(payload)
            root = Path(tmp)
            item = {'id': 'kali', 'kind': 'kali-torrent', 'path': 'Installers/Kali'}
            resolved = ('https://example.com/sample.iso.torrent', 'sample.iso', 'sha256', hashlib.sha256(payload).hexdigest())
            with patch('archive.request', return_value=Response(b'metadata')), patch('torrent_client.wait_for_image', return_value=source):
                self.assertEqual(archive.sync_item(root, item, resolved), 'downloaded and verified')
            self.assertEqual(source.read_bytes(), payload)
            self.assertEqual((root / 'Installers/Kali/sample.iso').read_bytes(), payload)
            with patch('archive.request', return_value=Response(b'metadata')), patch('torrent_client.wait_for_image', return_value=source):
                with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                    archive.sync_item(root, item, (*resolved[:3], 'a' * 64))
            self.assertFalse(list(root.rglob('*.part')))
            self.assertEqual((root / 'Installers/Kali/sample.iso').read_bytes(), payload)
