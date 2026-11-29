"""Integration tests for generated reports and Makefile cleanup."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent


class ReportTests(unittest.TestCase):
    def test_reports_are_written_under_current_directory(self):
        """Generated reports stay under the working directory's reports folder."""
        with tempfile.TemporaryDirectory(prefix='planner test ') as directory:
            result = subprocess.run(
                [sys.executable, str(ROOT / 'retirement_planner.py'),
                 '--config', str(ROOT / 'config.yaml')],
                cwd=directory, capture_output=True, text=True, check=True,
            )
            workdir = Path(directory)
            reports = workdir / 'reports'
            for name in ('accumulation_phase.csv', 'retirement_phase.csv',
                         'accumulation_chart.png', 'retirement_chart.png',
                         'retirement_accounts_chart.png'):
                self.assertTrue((reports / name).is_file(), name)
                self.assertFalse((workdir / name).exists(), name)
            pdfs = list(reports.glob('retirement_report_*.pdf'))
            self.assertEqual(len(pdfs), 1)
            self.assertFalse(list(workdir.glob('retirement_report_*.pdf')))
            self.assertIn('reports/accumulation_phase.csv', result.stdout)
            self.assertIn('reports/retirement_phase.csv', result.stdout)
            self.assertIn(f'reports/{pdfs[0].name}', result.stdout)

    def test_make_cleanup_only_removes_pdfs_in_reports(self):
        """Make cleanup previews and removes only matching PDFs in reports."""
        with tempfile.TemporaryDirectory(prefix='planner test ') as directory:
            workdir = Path(directory)
            shutil.copy2(ROOT / 'Makefile', workdir)
            shutil.copy2(ROOT / 'clean_reports.sh', workdir)

            def make(target):
                return subprocess.run(
                    ['make', target], cwd=workdir, capture_output=True,
                    text=True, check=True,
                    env={**os.environ, 'NO_CONFIRM': '1'},
                )

            make('clean-dry')
            make('clean')
            reports = workdir / 'reports'
            reports.mkdir()
            pdf = reports / 'retirement_report_20260101_000000.pdf'
            pdf.touch()
            spaced_pdf = reports / 'retirement_report_extra copy.pdf'
            spaced_pdf.touch()
            csv = reports / 'retirement_phase.csv'
            csv.touch()
            other_pdf = workdir / pdf.name
            other_pdf.touch()

            preview = make('clean-dry').stdout
            self.assertIn(pdf.name, preview)
            self.assertIn(spaced_pdf.name, preview)
            self.assertTrue(pdf.exists())
            self.assertTrue(spaced_pdf.exists())
            make('clean')
            self.assertFalse(pdf.exists())
            self.assertFalse(spaced_pdf.exists())
            self.assertTrue(csv.exists())
            self.assertTrue(other_pdf.exists())


if __name__ == '__main__':
    unittest.main()
