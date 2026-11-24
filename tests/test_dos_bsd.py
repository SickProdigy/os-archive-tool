import unittest
from unittest.mock import patch

import archive


class DosBsdTests(unittest.TestCase):
    def test_freedos_selects_stable_exact_usb_edition_with_strong_checksum(self):
        name = 'FD14-FullUSB.zip'
        page = '<a href="https://download.freedos.org/1.4/' + name + '">USB</a>'
        page += '<a href="https://download.freedos.org/test/FD26-FullUSB.zip">test</a>'
        page += '<a href="https://download.freedos.org/1.4/FD14-LiteUSB.zip">lite</a>'
        sums = 'a' * 32 + '  ' + name + '\n' + 'b' * 64 + '  ' + name
        with patch('archive.fetch', side_effect=[page, sums]):
            result = archive.resolve({'kind': 'freedos', 'edition': 'FullUSB', 'url': 'https://www.freedos.org/download/', 'sums_url': 'https://www.freedos.org/download/verify.txt'})
        self.assertEqual(result, ('https://download.freedos.org/1.4/' + name, name, 'sha256', 'b' * 64))

    def test_openbsd_uses_announced_release_and_exact_architecture_usb(self):
        page = 'The current release is\n<a href="80.html">OpenBSD 8.0</a>'
        sums = 'SHA256 (install80.img) = ' + 'a' * 64 + '\nSHA256 (install80.iso) = ' + 'b' * 64
        with patch('archive.fetch', side_effect=[page, sums]) as fetch:
            result = archive.resolve({'kind': 'openbsd', 'url': 'https://www.openbsd.org/', 'architecture': 'i386', 'format': 'img'})
        self.assertEqual(result, ('https://cdn.openbsd.org/pub/OpenBSD/8.0/i386/install80.img', 'install80.img', 'sha256', 'a' * 64))
        self.assertEqual(fetch.call_args.args[0], 'https://cdn.openbsd.org/pub/OpenBSD/8.0/i386/SHA256')

    def test_netbsd_uses_formal_release_and_compressed_usb_format(self):
        page = 'The latest formal release is <a href="formal-11/NetBSD-11.1.html">NetBSD 11.1</a>'
        name = 'NetBSD-11.1-amd64-install.img.gz'
        with patch('archive.fetch', side_effect=[page, 'SHA512 (' + name + ') = ' + 'a' * 128]):
            result = archive.resolve({'kind': 'netbsd', 'url': 'https://www.netbsd.org/releases/formal.html', 'architecture': 'amd64', 'image_suffix': '-install.img.gz'})
        self.assertEqual(result, ('https://cdn.netbsd.org/pub/NetBSD/images/11.1/' + name, name, 'sha512', 'a' * 128))

    def test_memtest_resolves_prefixed_checksum_filename_without_extracting(self):
        name = 'mt86plus_9.00_x86_64.grub.iso.zip'
        page = '<a href="/download/v9.00/sha256sum.txt">stable</a><a href="/download/nightly/sha256sum.txt">nightly</a>'
        with patch('archive.fetch', side_effect=[page, 'b' * 64 + '  v9.00/' + name]):
            result = archive.resolve({'kind': 'memtest86plus', 'url': 'https://www.memtest.org/', 'filename': 'mt86plus_{version}_x86_64.grub.iso.zip'})
        self.assertEqual(result, ('https://www.memtest.org/download/v9.00/' + name, name, 'sha256', 'b' * 64))

    def test_missing_publisher_digest_never_falls_back_to_md5(self):
        page = '<a href="https://download.freedos.org/1.4/FD14-LiveCD.zip">CD</a>'
        with patch('archive.fetch', side_effect=[page, 'a' * 32 + '  FD14-LiveCD.zip']):
            with self.assertRaisesRegex(ValueError, 'No sha256'):
                archive.resolve({'kind': 'freedos', 'edition': 'LiveCD', 'url': 'https://www.freedos.org/download/', 'sums_url': 'https://www.freedos.org/download/verify.txt'})
