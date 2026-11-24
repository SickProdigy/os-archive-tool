import unittest
from unittest.mock import patch

import archive


class BootToolTests(unittest.TestCase):
    def test_sourceforge_stable_versions_exact_relative_checksum_and_iso_format(self):
        base = 'https://sourceforge.net/projects/tool/files/'
        pattern = r'(?P<version>[0-9.]+s[0-9]+)/bundle_(?P=version)/tool-(?P=version)-multiarch.iso'
        links = [base + v + '/bundle_' + v + '/tool-' + v + '-multiarch.iso/download' for v in ['2.04s1', '2.06s4']]
        links.append(base + '2.08s1-beta/bundle_2.08s1-beta/tool-2.08s1-beta-multiarch.iso/download')
        page = ''.join('<a href="' + u + '">ISO</a>' for u in links)
        page += '<pre>' + 'a' * 64 + '  ./bundle_2.04s1/tool-2.04s1-multiarch.iso\n'
        page += 'b' * 64 + '  ./bundle_2.06s4/tool-2.06s4-multiarch.iso</pre>'
        item = {'kind': 'publisher-image', 'url': 'https://publisher.example/stable/',
                'mirror_base': base, 'download_base': 'https://downloads.sourceforge.net/project/tool/',
                'pattern': pattern, 'sourceforge_links': True, 'version_group': 'version',
                'checksum_source': 'page', 'checksum_name_format': '{parent}/{name}'}
        with patch('archive.fetch', return_value=page):
            resolved = archive.resolve(item)
        self.assertEqual(resolved, ('https://downloads.sourceforge.net/project/tool/2.06s4/bundle_2.06s4/tool-2.06s4-multiarch.iso', 'tool-2.06s4-multiarch.iso', 'sha256', 'b' * 64))
        with patch('archive.fetch', return_value=page.replace('  ./bundle_2.06s4/', '  ./wrong-directory/')):
            with self.assertRaisesRegex(ValueError, 'No sha256'):
                archive.resolve(item)

    def test_grml_selects_full_pc_iso_and_matching_publisher_manifest(self):
        name = 'grml-full-2026.09-amd64.iso'
        page = '<a href=https://download.grml.org/' + name + '>full PC</a>'
        page += '<a href=https://download.grml.org/grml-full-2026.09-arm64.iso>ARM</a>'
        page += '<a href=https://download.grml.org/grml-small-2026.09-amd64.iso>small</a>'
        page += '<a href=https://ftp-master.grml.org/SHA256SUMS-2026.09>sums</a>'
        with patch('archive.fetch', side_effect=[page, 'c' * 64 + '  ' + name]) as fetch:
            result = archive.resolve({'kind': 'grml', 'url': 'https://grml.org/download/'})
        self.assertEqual(result, ('https://download.grml.org/' + name, name, 'sha256', 'c' * 64))
        self.assertEqual(fetch.call_args.args[0], 'https://ftp-master.grml.org/SHA256SUMS-2026.09')
        with patch('archive.fetch', return_value=page.replace('SHA256SUMS-2026.09', 'SHA256SUMS-2026.08')):
            with self.assertRaisesRegex(ValueError, 'matching publisher-linked'):
                archive.resolve({'kind': 'grml', 'url': 'https://grml.org/download/'})
