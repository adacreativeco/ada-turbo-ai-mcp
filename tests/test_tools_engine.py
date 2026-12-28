import socket
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from ada_turbo.tools_engine import audit_seo_url, calculate_cfo_metrics, check_brand_domains


class TestToolsEngine(unittest.TestCase):
    def test_cfo_mrr_exact_math(self):
        res = calculate_cfo_metrics(
            "mrr",
            {
                "start_mrr": 100000,
                "new_mrr": 20000,
                "expansion_mrr": 5000,
                "reactivation_mrr": 2000,
                "contraction_mrr": 1000,
                "churn_mrr": 3000,
            },
        )
        m = res["metrics"]
        self.assertEqual(m["net_mrr_change"], 23000)
        self.assertEqual(m["ending_mrr"], 123000)
        self.assertAlmostEqual(m["nrr_pct"], 101.0)
        self.assertAlmostEqual(m["grr_pct"], 96.0)

    def test_cfo_unit_economics_exact_math(self):
        res = calculate_cfo_metrics(
            "unit_economics",
            '{"arpu": 100, "gross_margin_pct": 80, "monthly_churn_pct": 2, "cac": 1000}',
        )
        m = res["metrics"]
        self.assertAlmostEqual(m["ltv"], 4000.0)
        self.assertAlmostEqual(m["ltv_cac_ratio"], 4.0)
        self.assertAlmostEqual(m["payback_months"], 12.5)

    def test_cfo_runway_scenarios(self):
        res = calculate_cfo_metrics(
            "runway",
            "cash_balance,1200000\nmonthly_revenue,100000\nmonthly_expenses,200000",
        )
        m = res["metrics"]
        self.assertAlmostEqual(m["net_burn"], 100000)
        self.assertAlmostEqual(m["runway_months"], 12.0)
        self.assertAlmostEqual(m["scenarios"]["cost_cut_20pct"]["runway_months"], 15.0)
        self.assertAlmostEqual(m["scenarios"]["crisis_50pct_burn"]["runway_months"], 8.0)

    def test_cfo_pnl(self):
        res = calculate_cfo_metrics("pnl", {"revenue": 500000, "cogs": 100000, "opex": 250000})
        m = res["metrics"]
        self.assertEqual(m["gross_profit"], 400000)
        self.assertAlmostEqual(m["gross_margin_pct"], 80.0)
        self.assertEqual(m["ebitda"], 150000)
        self.assertAlmostEqual(m["ebitda_margin_pct"], 30.0)

    @patch("ada_turbo.tools_engine.validate_public_url", return_value=(True, ""))
    @patch("ada_turbo.tools_engine._safe_fetch")
    def test_seo_audit_mocked(self, mock_fetch, _mock_validate):
        sample_html = (
            "<html><head>"
            "<title>ADA Turbo — Creative Agency OS</title>"
            "<meta name='description' content='Full-scale creative agency operating system with 26 specialized AI roles over MCP and Pixel Office.'/>"
            "<link rel='canonical' href='https://example.com/'/>"
            "<meta property='og:title' content='ADA Turbo'/>"
            "<meta property='og:type' content='website'/>"
            "</head><body><h1>ADA Turbo</h1><img src='a.png' alt='Logo'/></body></html>"
        )
        mock_fetch.side_effect = [
            (200, sample_html),
            (200, "User-agent: *\nAllow: /"),
            (200, "<urlset/>"),
        ]
        res = audit_seo_url("https://example.com/")
        self.assertEqual(res["score"], 100)
        self.assertTrue(res["robots_txt"])
        self.assertTrue(res["sitemap_xml"])

    def test_seo_audit_blocks_localhost(self):
        res = audit_seo_url("http://127.0.0.1:8000/")
        self.assertIn("error", res)
        self.assertEqual(res["score"], 0)

    @patch("ada_turbo.tools_engine.socket.getaddrinfo")
    def test_check_brand_domains_mocked(self, mock_dns):
        def fake_dns(host, _port):
            if host.endswith(".com"):
                return [(None, None, None, None, ("93.184.216.34", 80))]
            raise socket.gaierror("not found")

        mock_dns.side_effect = fake_dns
        res = check_brand_domains(["NovaPay"], tlds=[".com", ".ai"])
        doms = res["results"][0]["domains"]
        self.assertEqual(doms["novapay.com"], "registered_or_resolving")
        self.assertEqual(doms["novapay.ai"], "no_dns_record")


if __name__ == "__main__":
    unittest.main()
