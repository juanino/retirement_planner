"""Tests for retirement funding shortfall estimates."""

from datetime import datetime
from io import StringIO
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from reportlab import rl_config
from rich.console import Console
import yaml

import retirement_planner
from retirement_planner import RetirementPlanner, SHORTFALL_TOLERANCE


class RetirementShortfallTests(unittest.TestCase):
    def setUp(self):
        config = {
            'current_age': 64,
            'retirement_age': 65,
            'life_expectancy': 67,
            'expected_return_rate': 0.1,
            'inflation_rate': 0,
            'expense_growth_rate': 0,
            'annual_retirement_expenses': 80,
            'retirement_tax_rate': 0.2,
            'accounts': {
                'traditional': {
                    'balance': 50,
                    'annual_contribution': 0,
                    'type': 'pre_tax',
                },
            },
            'withdrawal_order': ['traditional'],
        }
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / 'config.yaml'
            config_path.write_text(yaml.safe_dump(config), encoding='utf-8')
            self.planner = RetirementPlanner(config_path)

    def estimate(self, balances):
        """Estimate the additional balance needed for the given accounts."""
        projection = self.planner.calculate_retirement_phase(balances)
        return self.planner.calculate_retirement_shortfall(balances, projection)

    def test_shortfall_covers_all_years_with_tax_and_growth(self):
        """The estimate covers all years and accounts for tax and growth."""
        balances = {'traditional': 50}
        shortfall = self.estimate(balances)
        self.assertEqual(shortfall, 123.56)
        enough = self.planner.calculate_retirement_phase({'traditional': 50 + shortfall})
        insufficient = self.planner.calculate_retirement_phase({'traditional': 50 + shortfall - 0.01})
        self.assertLessEqual(enough['Unmet_Expenses'].max(), SHORTFALL_TOLERANCE)
        self.assertGreater(insufficient['Unmet_Expenses'].max(), SHORTFALL_TOLERANCE)

    def test_zero_savings_can_be_sufficient_when_income_covers_expenses(self):
        """Income can fund retirement even when savings start at zero."""
        self.planner.config['annual_social_security'] = 80
        self.planner.config['social_security_start_age'] = 66
        balances = {'traditional': 0}
        projection = self.planner.calculate_retirement_phase(balances)
        self.assertEqual(projection['Age'].tolist(), [65, 66, 67])
        self.assertEqual(self.estimate(balances), 0)

    def test_unavailable_balance_does_not_hide_unmet_expenses(self):
        """Balances outside the withdrawal order cannot cover expenses."""
        self.planner.config['accounts']['cash'] = {
            'balance': 1000, 'annual_contribution': 0, 'type': 'cash',
        }
        projection = self.planner.calculate_retirement_phase({'traditional': 0, 'cash': 1000})
        self.assertGreater(projection.iloc[-1]['Total_Balance'], 0)
        self.assertGreater(projection['Unmet_Expenses'].max(), 0)
        self.assertGreater(self.planner.calculate_retirement_shortfall(
            {'traditional': 0, 'cash': 1000}, projection), 0)

    def test_empty_withdrawal_order_reports_unavailable_estimate(self):
        """An empty withdrawal order cannot yield a shortfall estimate."""
        self.planner.config['withdrawal_order'] = []
        self.assertIsNone(self.estimate({'traditional': 50}))

    def test_console_and_pdf_show_retirement_shortfall(self):
        """Verify shortfall, retirement year, and a separate PDF metrics page."""
        output = StringIO()
        self.planner.config['current_annual_income'] = 100
        self.planner.console = Console(file=output, width=160)
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(retirement_planner, 'REPORTS_DIR', Path(directory)), \
                patch.object(rl_config, 'pageCompression', 0), \
                patch.object(retirement_planner, 'datetime', wraps=datetime) as clock:
            clock.now.return_value = datetime(2030, 12, 31)
            results = self.planner.generate_full_projection()

            # Accumulation grows the original balance to $55 before retirement.
            self.assertEqual(results['retirement_shortfall'], 118.56)
            self.assertIn('Additional balance needed at retirement: $118.56 in traditional', output.getvalue())
            pdf = next(Path(directory).glob('retirement_report_*.pdf'))
            self.assertIn(b'Extra needed at retirement:', pdf.read_bytes())
            self.assertIn(b'$118.56 in traditional', pdf.read_bytes())
            self.assertIn(b'1 years \\(2031\\)', pdf.read_bytes())
            streams = re.findall(rb'stream\r?\n(.*?)endstream', pdf.read_bytes(), re.DOTALL)
            metrics_page = next(stream for stream in streams if b'Key Financial Metrics' in stream)
            for label in (b'Total Contributions:', b'Investment Gains:', b'Total Accumulated:',
                          b'Total Taxes Paid', b'Income Replacement Ratio:'):
                self.assertIn(label, metrics_page)
            self.assertNotIn(b'Account Information', metrics_page)


if __name__ == '__main__':
    unittest.main()
