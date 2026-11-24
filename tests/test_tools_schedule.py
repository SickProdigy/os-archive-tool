import argparse
import contextlib
import datetime as dt
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import archive


class ToolsScheduleTests(unittest.TestCase):
    def setup_archive(self, directory):
        root = Path(directory)
        catalog = root / 'catalog.json'
        catalog.write_text(json.dumps([
            {'id': 'os', 'kind': 'sums'},
            {'id': 'tool', 'kind': 'sums', 'cadence': 'weekly'},
        ]))
        return root, argparse.Namespace(root=str(root), catalog=str(catalog), only=None, tools=False, command='sync')

    def cycle(self, args, now):
        with contextlib.redirect_stdout(io.StringIO()):
            return archive.daemon_cycle(args, now)

    def test_full_success_sets_both_markers_and_avoids_duplicate_tools_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, args = self.setup_archive(tmp)
            now = dt.datetime(2026, 11, 24, tzinfo=dt.timezone.utc)
            with patch('archive.run', return_value=0) as run:
                self.assertEqual(self.cycle(args, now), 0)
                self.assertEqual(self.cycle(args, now), 0)
            run.assert_called_once_with(args)
            self.assertEqual((root / '.os-archive-month').read_text(), '2026-11')
            self.assertEqual((root / '.os-archive-tools-week').read_text(), '2026-W48')

    def test_new_week_updates_only_tools_and_keeps_monthly_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, args = self.setup_archive(tmp)
            (root / '.os-archive-month').write_text('2026-11')
            (root / '.os-archive-tools-week').write_text('2026-W47')
            with patch('archive.run', return_value=0) as run:
                self.cycle(args, dt.datetime(2026, 11, 24, tzinfo=dt.timezone.utc))
            selected = run.call_args.args[0]
            self.assertEqual(selected.only, ['tool'])
            self.assertEqual(selected.report_name, 'tools-update-report.json')
            self.assertIsNone(args.only)
            self.assertEqual((root / '.os-archive-month').read_text(), '2026-11')

    def test_failed_tools_pass_remains_due_without_invalidating_successful_os_month(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, args = self.setup_archive(tmp)
            (root / '.os-archive-month').write_text('2026-11')
            (root / '.os-archive-tools-week').write_text('2026-W47')
            with patch('archive.run', return_value=1) as run:
                self.assertEqual(self.cycle(args, dt.datetime(2026, 11, 24, tzinfo=dt.timezone.utc)), 1)
                self.assertEqual(self.cycle(args, dt.datetime(2026, 11, 25, tzinfo=dt.timezone.utc)), 1)
            self.assertEqual(run.call_count, 2)
            self.assertEqual((root / '.os-archive-tools-week').read_text(), '2026-W47')
            self.assertEqual((root / '.os-archive-month').read_text(), '2026-11')

    def test_failed_full_pass_attempts_tools_once_and_does_not_set_success_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, args = self.setup_archive(tmp)
            with patch('archive.run', return_value=1) as run:
                self.assertEqual(self.cycle(args, dt.datetime(2026, 11, 24, tzinfo=dt.timezone.utc)), 1)
            run.assert_called_once_with(args)
            self.assertFalse((root / '.os-archive-month').exists())
            self.assertFalse((root / '.os-archive-tools-week').exists())

    def test_explicit_os_only_selection_does_not_run_unselected_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, args = self.setup_archive(tmp)
            args.only = ['os']
            (root / '.os-archive-month').write_text('2026-11')
            with patch('archive.run') as run:
                self.assertEqual(self.cycle(args, dt.datetime(2026, 11, 24, tzinfo=dt.timezone.utc)), 0)
            run.assert_not_called()

    def test_iso_week_year_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, args = self.setup_archive(tmp)
            (root / '.os-archive-month').write_text('2027-01')
            with patch('archive.run', return_value=0):
                self.cycle(args, dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc))
            self.assertEqual((root / '.os-archive-tools-week').read_text(), '2026-W53')

    def test_one_shot_tools_report_does_not_replace_monthly_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, args = self.setup_archive(tmp)
            args.tools = True
            (root / 'update-report.json').write_text('preserved full report')
            with patch('archive.resolve', return_value=('https://example.com/tool.iso', 'tool.iso', 'sha256', 'a' * 64)), patch('archive.sync_item', return_value='verified existing') as sync, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(archive.run(args), 0)
            self.assertEqual(sync.call_count, 1)
            self.assertEqual((root / 'update-report.json').read_text(), 'preserved full report')
            self.assertEqual(json.loads((root / 'tools-update-report.json').read_text())[0]['id'], 'tool')
