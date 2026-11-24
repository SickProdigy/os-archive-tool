import unittest
from unittest.mock import patch
import archive


class MediCatTests(unittest.TestCase):
    item = {'kind': 'medicat', 'url': 'https://publisher/table', 'checksum_url': 'https://publisher/history'}

    def table(self, version='21.12', published=True):
        name = f'MediCat.USB.v{version}.7z'
        mirror = 'https://files.dog/OD%20Rips/MediCat/v' + version + '/' + name if published else ''
        return '{L"' + version + '", L"' + name + '", 0, "", L"", L"' + mirror + '", L"", L"", L"", L""},'

    def resolve(self, entries, sums=None):
        table = 'kMediCatReleases[] = {\n' + entries + '\n};'
        sums = sums if sums is not None else "sha256hash='" + 'a' * 64 + "'\nlocation='MediCat.USB.v21.12.7z'\n"
        with patch('archive.fetch', side_effect=[table, sums]):
            return archive.resolve(self.item)

    def test_full_archive_with_publisher_checksum_ignores_unpublished_placeholder(self):
        result = self.resolve(self.table() + self.table('26.12', published=False))
        self.assertEqual(result[1:], ('MediCat.USB.v21.12.7z', 'sha256', 'a' * 64))

    def test_new_release_cannot_use_old_releases_checksum(self):
        with self.assertRaisesRegex(ValueError, 'No publisher SHA256 for MediCat 26.12'):
            self.resolve(self.table() + self.table('26.12'))

    def test_missing_or_weak_checksum_rejected(self):
        for sums in ['', "sha256hash='" + 'a' * 40 + "'\nlocation='MediCat.USB.v21.12.7z'"]:
            with self.subTest(sums=sums), self.assertRaisesRegex(ValueError, 'No publisher SHA256'):
                self.resolve(self.table(), sums)

    def test_unexpected_mirror_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Unexpected MediCat download mirror'):
            self.resolve(self.table().replace('https://files.dog/', 'https://untrusted.example/'))

    def test_changed_metadata_layout_is_explicit_error(self):
        with patch('archive.fetch', return_value='new installer layout'), self.assertRaisesRegex(ValueError, 'release table'):
            archive.resolve(self.item)
