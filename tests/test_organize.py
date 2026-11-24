import json
from pathlib import Path
import tempfile
import unittest

import organize


CATALOG = [{'id': 'debian', 'path': 'Installers/Linux/Debian/amd64-netinst',
            'pattern': r'debian-[0-9.]+-amd64-netinst.iso'}]


class OrganizationTests(unittest.TestCase):
    def put(self, root, relative, data=b'original content'):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_plan_is_read_only_and_collision_refuses_all_moves(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            old = self.put(root, 'Linux/debian-12.0-amd64-netinst.iso')
            moves = organize.plan(root, CATALOG)
            self.assertTrue(old.exists())
            self.put(root, moves[0]['destination'], b'collision')
            with self.assertRaisesRegex(ValueError, 'collision'):
                organize.apply(root, moves)
            self.assertTrue(old.exists())

    def test_migration_preserves_files_bundles_and_original_compression(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.put(root, 'Linux/debian-12.0-amd64-netinst.iso', b'older installer')
            self.put(root, 'Linux/debian-13.0-amd64-netinst.iso', b'newer installer')
            self.put(root, 'Arm/retropie-buster-4.8-rpi4_400.img.gz', b'compressed bytes')
            self.put(root, 'Windows/Vmware/example/disk.part01.rar', b'part one')
            self.put(root, 'Windows/Vmware/example/disk.part02.rar', b'part two')
            moves = organize.plan(root, CATALOG)
            result = organize.apply(root, moves)
            self.assertEqual(result['files'], 5)
            self.assertEqual((root / 'Installers/Linux/Debian/amd64-netinst/debian-13.0-amd64-netinst.iso').read_bytes(), b'newer installer')
            self.assertEqual((root / 'Installers/Linux/Debian/amd64-netinst/debian-12.0-amd64-netinst.iso').read_bytes(), b'older installer')
            self.assertEqual((root / 'ARM/RetroPie/rpi4_400/retropie-buster-4.8-rpi4_400.img.gz').read_bytes(), b'compressed bytes')
            self.assertEqual((root / 'Virtual-Machines/Windows/VMware/example/disk.part02.rar').read_bytes(), b'part two')
            self.assertEqual(organize.plan(root, CATALOG), [])
            self.assertEqual(len(list((root / '.organization').glob('*-verified.json'))), 1)

    def test_previously_managed_and_older_download_remain_in_same_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.put(root, 'Current/debian/debian-13.0-amd64-netinst.iso', b'verified media')
            self.put(root, 'Current/debian/latest.json', b'{}')
            self.put(root, 'Linux/debian-12.0-amd64-netinst.iso', b'old media')
            moves = organize.plan(root, CATALOG)
            organize.apply(root, moves)
            self.assertTrue((root / 'Installers/Linux/Debian/amd64-netinst/latest.json').exists())
            self.assertTrue((root / 'Installers/Linux/Debian/amd64-netinst/debian-12.0-amd64-netinst.iso').exists())

    def test_merge_legacy_preserves_existing_path_when_names_collide(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.put(root, 'Tools/netboot.xyz/ISO/netboot.xyz.iso', b'current')
            self.put(root, 'Legacy/Tools/netboot.xyz/ISO/netboot.xyz.iso', b'older')
            moves = organize.merge_legacy_plan(root)
            self.assertNotEqual(moves[0]['destination'], 'Tools/netboot.xyz/ISO/netboot.xyz.iso')
            organize.apply(root, moves)
            self.assertEqual((root / 'Tools/netboot.xyz/ISO/netboot.xyz.iso').read_bytes(), b'current')
            self.assertEqual((root / moves[0]['destination']).read_bytes(), b'older')
            self.assertFalse((root / 'Legacy').exists())

    def test_tails_iso_media_and_ubuntu_editions_have_consistent_destinations(self):
        for filename, expected in [
            ('tails-amd64-5.9-for-vm.iso', 'Installers/Linux/Tails'),
            ('tails-amd64-5.20.iso', 'Installers/Linux/Tails'),
            ('ubuntu-16.04.7-server-amd64.iso', 'Installers/Linux/Ubuntu/amd64-server'),
            ('ubuntu-16.04.6-server-i386.iso', 'Installers/Linux/Ubuntu/i386-server'),
            ('ubuntu-16.04.6-desktop-i386.iso', 'Installers/Linux/Ubuntu/i386-desktop'),
            ('ubuntu-26.04.1-live-server-amd64.iso', 'Installers/Linux/Ubuntu/amd64-server')]:
            with self.subTest(filename=filename):
                self.assertEqual(organize.classify(Path(filename), []), expected)


if __name__ == '__main__':
    unittest.main()
