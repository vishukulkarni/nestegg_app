# verify_app.py
import sys
from unittest.mock import MagicMock

# 1. Mock dependencies that might be missing in this Python environment
sys.modules['streamlit'] = MagicMock()
sys.modules['pdfplumber'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.genai'] = MagicMock()
sys.modules['google.genai.types'] = MagicMock()

# 2. Run unit tests
import unittest
from datetime import datetime

# Import components from app.py
from app import (
    Transaction,
    Subscription,
    Category,
    normalise_date,
    detect_bank,
    normalise_vendor,
    build_spending_signal,
    filter_to_flagged
)

class TestAppLogic(unittest.TestCase):

    def test_normalise_date(self):
        """Verify normalisation of various date string formats."""
        self.assertEqual(normalise_date("2024-01-03"), "2024-01-03")
        self.assertEqual(normalise_date("03/01/2024"), "2024-01-03")
        self.assertEqual(normalise_date("3 Jan 2024"), "2024-01-03")
        self.assertEqual(normalise_date("03-01-24"), "2024-01-03")

    def test_detect_bank(self):
        """Verify that bank detection works based on headers."""
        monzo_headers = ["date", "name", "type", "category", "amount", "currency"]
        self.assertEqual(detect_bank(monzo_headers), "monzo")

        starling_headers = ["date", "counter party", "amount", "reference"]
        self.assertEqual(detect_bank(starling_headers), "starling")

        unknown_headers = ["some", "random", "columns"]
        self.assertEqual(detect_bank(unknown_headers), "generic")

    def test_normalise_vendor(self):
        """Verify regex vendor extraction and category categorization."""
        vendor, category = normalise_vendor("NETFLIX.COM CARD PAYMENT")
        self.assertEqual(vendor, "Netflix")
        self.assertEqual(category, Category.STREAMING)

        vendor, category = normalise_vendor("OCTOPUS ENERGY LTD")
        self.assertEqual(vendor, "Octopus Energy")
        self.assertEqual(category, Category.UTILITIES)

        # Non-matching vendor
        self.assertIsNone(normalise_vendor("UNKNOWN CORNER SHOP"))

    def test_build_spending_signal_privacy_and_math(self):
        """Verify build_spending_signal correctness and privacy boundary."""
        txns = [
            Transaction(date="2024-01-01", description="NETFLIX.COM REF 123", amount=-17.99),
            Transaction(date="2024-02-01", description="NETFLIX.COM REF 456", amount=-17.99),
            # Non-subscription transactions (should be ignored)
            Transaction(date="2024-01-15", description=" Sainsbury's Local", amount=-12.50),
            # Single annual-like utility payment
            Transaction(date="2024-01-10", description="BRITISH GAS PAYMENTS ANNUAL", amount=-120.00),
        ]

        signal = build_spending_signal(txns)

        # 1. Total count checks
        self.assertEqual(signal["subscription_count"], 2)
        
        # 2. Check vendor details
        netflix_sub = next(s for s in signal["subscriptions"] if s["vendor"] == "Netflix")
        self.assertEqual(netflix_sub["monthly_amount"], 17.99)
        self.assertEqual(netflix_sub["frequency"], "monthly")
        self.assertEqual(netflix_sub["category"], "streaming")
        self.assertEqual(netflix_sub["months_active"], 2)

        # 3. Check annual heuristic (avg > 60 and count == 1)
        bg_sub = next(s for s in signal["subscriptions"] if s["vendor"] == "British Gas")
        self.assertEqual(bg_sub["frequency"], "annual")
        self.assertEqual(bg_sub["monthly_amount"], 10.00) # 120 / 12
        self.assertEqual(bg_sub["annual_cost"], 120.00)

        # 4. Strict Privacy Verification: Ensure description is NEVER output
        for sub in signal["subscriptions"]:
            # None of the output dictionaries should carry 'description'
            self.assertNotIn("description", sub)
            # Verify no transaction descriptions leak into keys
            for key, val in sub.items():
                if isinstance(val, str):
                    self.assertNotIn("REF 123", val)
                    self.assertNotIn(" Sainsbury's", val)

    def test_filter_to_flagged(self):
        """Verify that filter_to_flagged correctly filters by vendor list."""
        signal = {
            "subscriptions": [
                {"vendor": "Netflix", "category": "streaming", "monthly_amount": 17.99},
                {"vendor": "Spotify", "category": "streaming", "monthly_amount": 11.99},
                {"vendor": "Octopus Energy", "category": "utilities", "monthly_amount": 80.00},
            ]
        }
        
        flagged_vendors = {"Netflix", "Spotify"}
        filtered = filter_to_flagged(signal, flagged_vendors)
        
        self.assertEqual(filtered["flagged_count"], 2)
        vendors = {s["vendor"] for s in filtered["subscriptions"]}
        self.assertEqual(vendors, {"Netflix", "Spotify"})

if __name__ == "__main__":
    unittest.main()
