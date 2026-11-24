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

    def test_enterprise_selects_latest_final_release_and_minimal_edition(self):
        listing = '<a href="9.9/">old</a><a href="10.3/">stable</a><a href="11.0-beta/">beta</a>'
        sums = '\n'.join('SHA256 (' + name + ') = ' + 'a' * 64 for name in [
            'Rocky-10.3-x86_64-minimal.iso', 'Rocky-10.3-x86_64-dvd1.iso',
            'Rocky-10-latest-x86_64-minimal.iso', 'Rocky-11.0-rc1-x86_64-minimal.iso'])
        with patch('archive.fetch', side_effect=[listing, sums]) as fetch:
            result = archive.resolve({'kind': 'versioned', 'url': 'https://example.com/',
                                      'subdirectory': 'isos/x86_64/', 'sums': 'CHECKSUM',
                                      'pattern': r'Rocky-[0-9.]+-x86_64-minimal\.iso'})
        self.assertEqual(result[1], 'Rocky-10.3-x86_64-minimal.iso')
        self.assertEqual(fetch.call_args.args[0], 'https://example.com/10.3/isos/x86_64/CHECKSUM')

    def test_leap_uses_advertised_release_and_versioned_online_build(self):
        landing = '<meta http-equiv="refresh" content="0; url=/leap/16.1/" />'
        name = 'Leap-16.1-online-installer-x86_64-Build60.2.install.iso'
        listing = ''.join('<a href="./' + n + '">' for n in [name,
            'Leap-16.1-offline-installer-x86_64-Build60.2.install.iso',
            'Leap-16.2-online-installer-x86_64-Build99.1.install.iso'])
        with patch('archive.fetch', side_effect=[landing, listing, 'a' * 128 + '  ' + name]):
            result = archive.resolve({'kind': 'opensuse-leap', 'url': 'https://get.opensuse.org/leap/',
                                      'algorithm': 'sha512', 'checksum_suffix': '.sha512'})
        self.assertEqual(result[:3], ('https://download.opensuse.org/distribution/leap/16.1/offline/' + name, name, 'sha512'))

    def test_nixos_pins_checksum_and_iso_to_same_immutable_release(self):
        name = 'nixos-minimal-26.05.14979.94c3211b0ee8-x86_64-linux.iso'
        url = 'https://releases.nixos.org/nixos/26.05/nixos-26.05.14979.94c3211b0ee8/' + name
        landing = '<a href="https://channels.nixos.org/nixos-26.05/latest-nixos-minimal-x86_64-linux.iso.sha256">minimal</a>'
        landing += '<a href="https://channels.nixos.org/nixos-unstable/latest-nixos-minimal-x86_64-linux.iso.sha256">unstable</a>'
        response = Response(('b' * 64 + '  ' + name).encode())
        response.url = url + '.sha256'
        with patch('archive.fetch', return_value=landing), patch('archive.request', return_value=response) as request:
            result = archive.resolve({'kind': 'nixos', 'url': 'https://nixos.org/download/'})
        self.assertEqual(result, (url, name, 'sha256', 'b' * 64))
        self.assertEqual(request.call_args.args[0], 'https://channels.nixos.org/nixos-26.05/latest-nixos-minimal-x86_64-linux.iso.sha256')

    def test_nixos_rejects_unexpected_redirect_or_mismatched_checksum(self):
        landing = '<a href="https://channels.nixos.org/nixos-26.05/latest-nixos-minimal-x86_64-linux.iso.sha256">minimal</a>'
        name = 'nixos-minimal-26.05.14979.94c3211b0ee8-x86_64-linux.iso'
        for url, message in [
            ('https://example.com/' + name + '.sha256', 'Unexpected NixOS'),
            ('https://releases.nixos.org/nixos/26.05/nixos-26.05.14979.94c3211b0ee8/' + name + '.sha256', 'No sha256')]:
            response = Response(('b' * 64 + '  other.iso').encode())
            response.url = url
            with self.subTest(url=url), patch('archive.fetch', return_value=landing), patch('archive.request', return_value=response):
                with self.assertRaisesRegex(ValueError, message):
                    archive.resolve({'kind': 'nixos', 'url': 'https://nixos.org/download/'})

    def test_ubuntu_previous_lts_groups_point_releases(self):
        listing = ''.join('<a href="' + v + '/">' for v in ['22.04.5', '24.04', '24.04.4', '24.04.5.1', '26.04', '26.04.1', '26.10'])
        name = 'ubuntu-24.04.5.1-desktop-amd64.iso'
        with patch('archive.fetch', side_effect=[listing, 'a' * 64 + '  ' + name]) as fetch:
            result = archive.resolve({'kind': 'ubuntu', 'url': 'https://releases.ubuntu.com/',
                                      'sums': 'SHA256SUMS', 'pattern': r'ubuntu-[0-9.]+-desktop-amd64.iso', 'lts_offset': 1})
        self.assertEqual(result[1], name)
        self.assertEqual(fetch.call_args.args[0], 'https://releases.ubuntu.com/24.04.5.1/SHA256SUMS')
        with patch('archive.fetch', return_value=listing), self.assertRaisesRegex(ValueError, 'lts_offset'):
            archive.resolve({'kind': 'ubuntu', 'url': 'https://example.com/', 'lts_offset': -1})

    def test_debian_pinned_major_uses_newest_matching_archived_point_release(self):
        name = 'debian-12.15.0-amd64-netinst.iso'
        item = {'kind': 'debian', 'release_series': '12',
                'url': 'https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/',
                'sums': 'SHA512SUMS', 'algorithm': 'sha512', 'pattern': r'debian-[0-9.]+-amd64-netinst.iso'}
        current = 'a' * 128 + '  debian-13.8.0-amd64-netinst.iso'
        listing = '<a href="12.9.0/"><a href="12.15.0/"><a href="13.7.0/"><a href="12.16.0-rc1/">'
        with patch('archive.fetch', side_effect=[current, listing, 'b' * 128 + '  ' + name]) as fetch:
            result = archive.resolve(item)
        self.assertEqual(result[1:], (name, 'sha512', 'b' * 128))
        self.assertEqual(fetch.call_args.args[0], 'https://cdimage.debian.org/cdimage/archive/12.15.0/amd64/iso-cd/SHA512SUMS')

    def test_debian_current_major_does_not_fall_back_to_older_archive(self):
        name = 'debian-13.8.0-amd64-DVD-1.iso'
        item = {'kind': 'debian', 'release_series': '13', 'url': 'https://example.com/current/amd64/iso-dvd/',
                'sums': 'SHA512SUMS', 'algorithm': 'sha512', 'pattern': r'debian-[0-9.]+-amd64-DVD-1.iso'}
        with patch('archive.fetch', return_value='a' * 128 + '  ' + name) as fetch:
            result = archive.resolve(item)
        self.assertEqual(result[1], name)
        self.assertTrue(all(c.args[0].endswith('/current/amd64/iso-dvd/SHA512SUMS') for c in fetch.call_args_list))

    def test_release_series_metadata_does_not_replace_primary_latest(self):
        data = b'older series newest point release'
        item = {'id': 'sample-12', 'path': 'Installers/Sample', 'metadata_file': 'latest-12.json'}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); folder = root / item['path']; folder.mkdir(parents=True)
            (folder / 'latest.json').write_text('primary latest unchanged')
            resolved = ('https://example.com/sample-12.iso', 'sample-12.iso', 'sha256', hashlib.sha256(data).hexdigest())
            with patch('archive.request', return_value=Response(data)):
                archive.sync_item(root, item, resolved)
            self.assertEqual((folder / 'latest.json').read_text(), 'primary latest unchanged')
            self.assertEqual(json.loads((folder / 'latest-12.json').read_text())['file'], 'sample-12.iso')
            with patch('archive.request', side_effect=AssertionError('must reuse verified file')):
                self.assertEqual(archive.sync_item(root, item, resolved), 'verified existing')
            with self.assertRaisesRegex(ValueError, 'escapes archive'):
                archive.sync_item(root, dict(item, metadata_file='../bad.json'), resolved)

    def test_fedora_server_selects_dvd_without_substituting_netinst(self):
        def row(version, variant, name):
            return {'version': version, 'arch': 'x86_64', 'subvariant': variant,
                    'link': 'https://example.com/' + name, 'sha256': 'a' * 64}
        rows = [row('45', 'Server', 'Fedora-Server-dvd-x86_64-45-1.4.iso'),
                row('45', 'Server', 'Fedora-Server-netinst-x86_64-45-1.4.iso'),
                row('45', 'Workstation', 'Fedora-Workstation-Live-x86_64-45-1.4.iso'),
                row('46_Beta', 'Server', 'Fedora-Server-dvd-x86_64-46-1.1.iso')]
        item = {'kind': 'fedora', 'url': 'https://example.com/releases.json', 'subvariant': 'Server',
                'pattern': r'Fedora-Server-dvd-x86_64-[0-9]+-[0-9.]+\.iso'}
        with patch('archive.fetch', return_value=json.dumps(rows)):
            self.assertEqual(archive.resolve(item)[1], 'Fedora-Server-dvd-x86_64-45-1.4.iso')
        with patch('archive.fetch', return_value=json.dumps(rows)), self.assertRaisesRegex(ValueError, 'exact Fedora'):
            archive.resolve(dict(item, pattern=r'.*\.iso'))

    def test_pop_os_uses_current_advertised_release_and_exact_gpu_edition(self):
        page = "fetchRelease('22.04', 'generic', 'amd64');fetchRelease('24.04', 'generic', 'amd64');fetchRelease('26.04-beta', 'generic', 'amd64')"
        url = 'https://iso.pop-os.org/24.04/amd64/generic/29/pop-os_24.04_amd64_generic_29.iso'
        image = {'version': '24.04', 'channel': 'generic', 'url': url, 'sha_sum': 'b' * 64}
        item = {'kind': 'pop-os', 'channel': 'generic', 'url': 'https://system76.com/download-pop/'}
        with patch('archive.fetch', side_effect=[page, json.dumps(image)]) as fetch:
            self.assertEqual(archive.resolve(item), (url, url.rsplit('/', 1)[1], 'sha256', 'b' * 64))
            self.assertEqual(fetch.call_args.args[0], 'https://api.pop-os.org/builds/24.04/generic?arch=amd64')
        for changes in [{'channel': 'nvidia'}, {'sha_sum': ''}, {'url': url.replace('iso.pop-os.org', 'example.com')}]:
            with self.subTest(changes=changes), patch('archive.fetch', side_effect=[page, json.dumps(dict(image, **changes))]):
                with self.assertRaisesRegex(ValueError, 'mismatch'):
                    archive.resolve(item)

    def test_publisher_mirror_requires_one_officially_linked_image_and_exact_checksum(self):
        name = 'EndeavourOS_Titan-Nova-2026.08.15.iso'
        base = 'https://mirror.example.com/iso/'
        item = {'kind': 'publisher-mirror', 'url': 'https://endeavouros.com/download/',
                'mirror_base': base, 'pattern': r'EndeavourOS_[A-Za-z0-9_-]+-[0-9]{4}\.[0-9]{2}\.[0-9]{2}\.iso',
                'algorithm': 'sha512', 'checksum_suffix': '.sha512sum'}
        page = '<a href="' + base + name + '">ISO</a>'
        with patch('archive.fetch', side_effect=[page, 'c' * 128 + '  ' + name]):
            self.assertEqual(archive.resolve(item), (base + name, name, 'sha512', 'c' * 128))
        with patch('archive.fetch', return_value=page.replace('mirror.example.com', 'unlisted.example.com')):
            with self.assertRaisesRegex(ValueError, 'Expected one'):
                archive.resolve(item)

    def test_sourceforge_flat_excludes_ahs_and_beta_mx_images(self):
        name = 'MX-25.3_Xfce_x64.iso'
        names = [name, 'MX-25.3_Xfce_ahs_x64.iso', 'MX-26_beta_Xfce_x64.iso']
        listing = ''.join('<a title="' + n + '">' for n in names)
        item = {'kind': 'sourceforge', 'project': 'mx-linux', 'folder': 'Final/Xfce',
                'flat': True, 'pattern': r'MX-[0-9.]+_Xfce_x64\.iso', 'checksum_suffix': '.sha256'}
        with patch('archive.fetch', side_effect=[listing, 'a' * 64 + '  ' + name]):
            self.assertEqual(archive.resolve(item)[1], name)

    def test_zorin_uses_matching_version_and_core_checksum(self):
        name = 'Zorin-OS-18.1-Core-64-bit.iso'
        url = 'https://mirrors.edge.kernel.org/zorinos-isos/18/' + name
        landing = '<a href="/os/download/18/core/">Core</a><a href="/os/download/18/education/">Education</a>'
        page = '<a href="' + url + '">ISO</a>'
        sums = '<strong>Zorin OS 18.1 Core 64-bit:</strong> <code>' + 'd' * 64 + '</code>'
        item = {'kind': 'zorin', 'url': 'https://zorin.com/os/download/', 'sums_url': 'https://help.zorin.com/checksums/'}
        with patch('archive.fetch', side_effect=[landing, page, sums]):
            self.assertEqual(archive.resolve(item), (url, name, 'sha256', 'd' * 64))
        for bad in [sums.replace('18.1', '18.0'), sums.replace('Core', 'Education')]:
            with self.subTest(sums=bad), patch('archive.fetch', side_effect=[landing, page, bad]):
                with self.assertRaisesRegex(ValueError, 'exact-version'):
                    archive.resolve(item)

    def test_zorin_transfer_mirror_must_be_linked_on_the_publisher_page(self):
        name = 'Zorin-OS-18.1-Core-64-bit.iso'
        base = 'https://mirror.umd.edu/zorin/'
        item = {'kind': 'zorin', 'url': 'https://zorin.com/os/download/',
                'sums_url': 'https://help.zorin.com/checksums/', 'mirror_base': base}
        landing = '<a href="/os/download/18/core/">Core</a>'
        page = '<a href="' + base + '18/' + name + '">ISO</a>'
        sums = '<strong>Zorin OS 18.1 Core 64-bit:</strong> <code>' + 'd' * 64 + '</code>'
        with patch('archive.fetch', side_effect=[landing, page, sums]):
            self.assertEqual(archive.resolve(item)[0], base + '18/' + name)
        with patch('archive.fetch', side_effect=[landing, page.replace(base, 'https://unlisted.example/')]):
            with self.assertRaisesRegex(ValueError, 'publisher-linked'):
                archive.resolve(item)


if __name__ == '__main__':
    unittest.main()
