import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import archive


class Response(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = {'Content-Length': str(len(data))}


class ArchiveTests(unittest.TestCase):
    def test_checksums_gnu_and_bsd(self):
        value = 'a' * 64
        for text in [value + ' *image.iso', 'SHA256 (image.iso) = ' + value]:
            self.assertEqual(archive.checksum(text, 'image.iso', 'sha256'), value)
        with self.assertRaises(ValueError):
            archive.checksum(value + ' other.iso', 'image.iso', 'sha256')

    def test_download_failure_preserves_previous_and_cleans_partial(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / 'Current' / 'sample'
            folder.mkdir(parents=True)
            dest = folder / 'image.iso'
            dest.write_bytes(b'working image')
            with patch('archive.request', return_value=Response(b'corrupt')):
                with self.assertRaises(ValueError):
                    archive.sync_item(root, {'id': 'sample'}, ('https://example.com/image.iso', 'image.iso', 'sha256', 'a' * 64))
            self.assertEqual(dest.read_bytes(), b'working image')
            self.assertFalse(dest.with_name('image.iso.part').exists())
            self.assertFalse((folder / 'latest.json').exists())

    def test_verified_download_and_reuse(self):
        data = b'installer image'
        resolved = ('https://example.com/image.iso', 'image.iso', 'sha256', hashlib.sha256(data).hexdigest())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch('archive.request', return_value=Response(data)):
                self.assertEqual(archive.sync_item(root, {'id': 'sample'}, resolved), 'downloaded and verified')
            with patch('archive.request', side_effect=AssertionError('must not download twice')):
                self.assertEqual(archive.sync_item(root, {'id': 'sample'}, resolved), 'verified existing')
            metadata = json.loads((root / 'Current/sample/latest.json').read_text())
            self.assertEqual(metadata['sha256'], resolved[3])

    def test_paths_cannot_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                archive.safe_child(Path(temp), '../elsewhere')

    def test_versions_remain_together_after_verified_download(self):
        data = b'new verified image'
        item = {'id': 'sample', 'path': 'Installers/Linux/Sample/amd64'}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / item['path']
            folder.mkdir(parents=True)
            (folder / 'sample-1.iso').write_bytes(b'old image')
            resolved = ('https://example.com/sample-2.iso', 'sample-2.iso', 'sha256', hashlib.sha256(data).hexdigest())
            with patch('archive.request', return_value=Response(data)):
                archive.sync_item(root, item, resolved)
            self.assertEqual((folder / 'sample-1.iso').read_bytes(), b'old image')
            self.assertEqual((folder / 'sample-2.iso').read_bytes(), data)

    def test_fixed_filename_keeps_existing_path_and_adds_changed_media_alongside(self):
        item = {'id': 'sample', 'path': 'Tools/Sample'}
        data = b'new image'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / item['path']
            folder.mkdir(parents=True)
            (folder / 'image.iso').write_bytes(b'old image')
            resolved = ('https://example.com/image.iso', 'image.iso', 'sha256', hashlib.sha256(data).hexdigest())
            with patch('archive.request', return_value=Response(data)):
                archive.sync_item(root, item, resolved)
            self.assertEqual((folder / 'image.iso').read_bytes(), b'old image')
            new_path = archive.versioned_path(folder, 'image.iso', resolved[3])
            self.assertEqual(new_path.read_bytes(), data)
            metadata = json.loads((folder / 'latest.json').read_text())
            self.assertEqual(metadata['file'], new_path.name)
            with patch('archive.request', side_effect=AssertionError('must reuse verified version')):
                self.assertEqual(archive.sync_item(root, item, resolved), 'verified existing')

    def test_natural_release_selection_excludes_prereleases(self):
        value = 'a' * 64
        sums = '\n'.join(value + '  ' + name for name in ['os-9.9.iso', 'os-10.1.iso', 'os-11.0-rc1.iso'])
        with patch('archive.fetch', return_value=sums):
            result = archive.resolve({'kind': 'sums', 'url': 'https://example.com/', 'pattern': r'os-[0-9.]+\.iso', 'sums': 'SHA256SUMS'})
        self.assertEqual(result[1], 'os-10.1.iso')

    def test_provider_failure_does_not_skip_other_sources(self):
        catalog = [{'id': 'broken', 'kind': 'sums'}, {'id': 'legacy', 'kind': 'manual', 'reason': 'Historical', 'url': 'https://example.com'}]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'catalog.json'
            path.write_text(json.dumps(catalog))
            import argparse
            args = argparse.Namespace(catalog=str(path), only=None, command='check')
            with patch('archive.resolve', side_effect=ValueError('offline')), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(archive.run(args), 1)
            rows = [json.loads(line) for line in output.getvalue().splitlines()]
            self.assertEqual([r['status'] for r in rows], ['error', 'manual'])

    def test_lock_released_after_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(RuntimeError):
                with archive.lock(root):
                    raise RuntimeError('crash')
            with archive.lock(root):
                pass

    def test_libreelec_excludes_staged_beta(self):
        def channel(name):
            return {'project': {'RPi2.arm': {'releases': {'0': {'image': {
                'name': name, 'sha256': 'a' * 64, 'subpath': ''}}}}}}
        data = {'LibreELEC-12.2': channel('LibreELEC-RPi2.arm-12.2.1.img.gz'),
                'LibreELEC-13.0': channel('LibreELEC-RPi2.arm-12.95.1.img.gz')}
        with patch('archive.fetch', return_value=json.dumps(data)):
            result = archive.resolve({'kind': 'libreelec', 'url': 'https://example.com/',
                                      'project': 'RPi2.arm', 'pattern': r'LibreELEC-RPi2.arm-[0-9.]+.img.gz'})
        self.assertEqual(result[1], 'LibreELEC-RPi2.arm-12.2.1.img.gz')

    def test_github_refuses_assets_without_sha256(self):
        data = {'assets': [{'name': 'image.iso', 'browser_download_url': 'https://example.com/image.iso'}]}
        with patch('archive.fetch', return_value=json.dumps(data)):
            with self.assertRaisesRegex(ValueError, 'no SHA256'):
                archive.resolve({'kind': 'github', 'repo': 'owner/repo', 'pattern': r'image.iso'})

    def test_ubuntu_tracks_lts_and_exact_edition(self):
        listing = '<a href="24.04.4/">old LTS</a><a href="26.04.1/">LTS</a><a href="26.10/">interim</a>'
        sums = 'a' * 64 + '  ubuntu-26.04.1-desktop-amd64.iso\n' + 'b' * 64 + '  ubuntu-26.04.1-live-server-amd64.iso'
        with patch('archive.fetch', side_effect=[listing, sums]) as fetch:
            result = archive.resolve({'kind': 'ubuntu', 'url': 'https://releases.ubuntu.com/',
                                      'sums': 'SHA256SUMS', 'pattern': r'ubuntu-[0-9.]+-desktop-amd64.iso'})
        self.assertEqual(result[1], 'ubuntu-26.04.1-desktop-amd64.iso')
        self.assertEqual(fetch.call_args.args[0], 'https://releases.ubuntu.com/26.04.1/SHA256SUMS')


if __name__ == '__main__':
    unittest.main()
