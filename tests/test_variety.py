import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import archive
import generate_catalog
from test_archive import Response


class VarietyTests(unittest.TestCase):
    def test_unquoted_publisher_links_and_inline_checksum_select_official_beta_not_nightly(self):
        name = 'haiku-r1beta6-x86_64-anyboot.iso'
        page = '<a href=https://mirror.example/haiku/r1beta6/' + name + '>official</a>'
        page += '<a href="https://mirror.example/haiku/nightly/haiku-nightly.iso">nightly</a>'
        page += '<pre>\n' + 'a' * 64 + '  ' + name + '\n</pre>'
        item = {'kind': 'publisher-image', 'url': 'https://www.haiku-os.org/get-haiku/',
                'mirror_base': 'https://mirror.example/haiku/', 'pattern': r'(r1beta[0-9]+)/haiku-\1-x86_64-anyboot\.iso',
                'checksum_source': 'page', 'maturity': 'beta'}
        with patch('archive.fetch', return_value=page):
            self.assertEqual(archive.resolve(item), ('https://mirror.example/haiku/r1beta6/' + name, name, 'sha256', 'a' * 64))
        with patch('archive.fetch', return_value=page.replace('  ' + name, '  other.iso')):
            with self.assertRaisesRegex(ValueError, 'No sha256'):
                archive.resolve(item)

    def test_scheme_relative_official_selection_maps_exact_release_to_approved_mirror(self):
        name = 'OI-hipster-gui-20261030.iso'
        page = '<a href="//dlc.openindiana.org/isos/hipster/20261030/' + name + '">GUI</a>'
        page += '<a href="//dlc.openindiana.org/isos/hipster/20261030/OI-hipster-minimal-20261030.iso">minimal</a>'
        item = {'kind': 'publisher-image', 'url': 'https://www.openindiana.org/downloads/',
                'mirror_base': 'https://dlc.openindiana.org/isos/', 'download_base': 'https://mirror.example/oi/',
                'pattern': r'hipster/[0-9]+/OI-hipster-gui-[0-9]+\.iso', 'checksum_suffix': '.sha256sum'}
        expected = 'https://mirror.example/oi/hipster/20261030/' + name
        with patch('archive.fetch', side_effect=[page, 'b' * 64 + '  ' + name]) as fetch:
            self.assertEqual(archive.resolve(item), (expected, name, 'sha256', 'b' * 64))
            self.assertEqual(fetch.call_args.args[0], expected + '.sha256sum')
        with patch('archive.fetch', return_value=page):
            with self.assertRaisesRegex(ValueError, 'HTTPS required'):
                archive.resolve(dict(item, download_base='http://mirror.example/oi/'))

    def test_ambiguous_publisher_images_are_not_silently_selected(self):
        page = '<a href=https://mirror.example/a.iso>A</a><a href=https://mirror.example/b.iso>B</a>'
        item = {'kind': 'publisher-image', 'url': 'https://publisher.example/', 'mirror_base': 'https://mirror.example/',
                'pattern': r'.*\.iso', 'checksum_source': 'page'}
        with patch('archive.fetch', return_value=page), self.assertRaisesRegex(ValueError, 'Expected one'):
            archive.resolve(item)

    def test_product_counts_do_not_count_freeDOS_variants_as_different_operating_systems(self):
        catalog = [
            {'kind': 'freedos', 'path': 'Installers/DOS/FreeDOS/LiveCD'},
            {'kind': 'freedos', 'path': 'Installers/DOS/FreeDOS/FullUSB'},
            {'kind': 'github', 'path': 'Installers/DOS/EDR-DOS/Boot-Floppy'},
            {'kind': 'sums', 'path': 'ARM/Alpine/aarch64'},
            {'kind': 'sums', 'path': 'Installers/Linux/Alpine/x86_64'},
            {'kind': 'sums', 'path': 'Tools/Rescuezilla/amd64'},
            {'kind': 'manual', 'path': 'Installers/DOS/SvarDOS'},
        ]
        self.assertEqual(generate_catalog.automatic_os_families(catalog), ['Alpine', 'EDR-DOS', 'FreeDOS'])

    def test_preview_maturity_is_retained_in_report_and_archive_pointer(self):
        payload = b'official preview image'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            item = {'id': 'preview', 'kind': 'github', 'path': 'Installers/Other/Preview', 'maturity': 'alpha'}
            catalog = root / 'catalog.json';catalog.write_text(json.dumps([item]))
            args = argparse.Namespace(catalog=str(catalog), root=str(root), only=None, command='sync')
            resolved = ('https://example.com/preview.iso', 'preview.iso', 'sha256', hashlib.sha256(payload).hexdigest())
            with patch('archive.resolve', return_value=resolved), patch('archive.request', return_value=Response(payload)), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(archive.run(args), 0)
            self.assertEqual(json.loads((root / 'update-report.json').read_text())[0]['maturity'], 'alpha')
            self.assertEqual(json.loads((root / item['path'] / 'latest.json').read_text())['maturity'], 'alpha')

    def test_edrdos_catalog_selects_bootable_image_not_kernel_only_or_dual_variant(self):
        import re
        catalog = json.loads((Path(__file__).resolve().parents[1] / 'catalog.json').read_text())
        item = next(x for x in catalog if x['id'] == 'edrdos-boot-image')
        self.assertTrue(re.fullmatch(item['pattern'], 'edrdos_20260309_image.zip'))
        self.assertFalse(re.fullmatch(item['pattern'], 'edrdos_20260309.zip'))
        self.assertFalse(re.fullmatch(item['pattern'], 'edrdos_20260309_image_dual.zip'))
