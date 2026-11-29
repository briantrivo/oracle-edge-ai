"""Automated unit & live HTTP E2E tests for OracleEdge AI."""

from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evidence_engine import OracleEdgeEngine, kl_divergence_bits  # noqa: E402
from market_feeds import FALLBACK_MARKETS, build_delphi_submission_payload  # noqa: E402
from server import OracleAppState, create_server  # noqa: E402


class TestOracleEdgeEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = OracleEdgeEngine()
        self.m0 = FALLBACK_MARKETS[0]
        self.m1 = FALLBACK_MARKETS[1]
        self.m2 = FALLBACK_MARKETS[2]

    def test_high_signal_official_evidence_accepted(self) -> None:
        res = self.engine.evaluate_evidence(
            market=self.m0,
            direction="NO",
            source_tier="official_filing",
            source_url="https://www.federalreserve.gov/fomc-2026-12.htm",
            note="FOMC signals hold on rates due to sticky core PCE.",
            confidence=0.9,
            solana_telemetry={"slot": 527425000, "blockhash": "TestBlockhash111"},
        )
        self.assertTrue(res["accepted"])
        rec = res["record"]
        self.assertEqual(rec["status"], "ACCEPTED")
        self.assertLess(rec["posterior_yes"], rec["prior_yes"])
        self.assertGreater(rec["info_gain_bits"], 0.05)
        self.assertGreater(rec["kelly_pct"], 0.0)
        self.assertTrue(rec["commitment_hash"].startswith("oe_"))

    def test_duplicate_url_rejected(self) -> None:
        url = "https://www.federalreserve.gov/fomc-2026-12.htm"
        r1 = self.engine.evaluate_evidence(
            market=self.m0, direction="NO", source_tier="official_filing", source_url=url, note="Note A"
        )
        r2 = self.engine.evaluate_evidence(
            market=self.m0, direction="NO", source_tier="official_filing", source_url=url + "/", note="Note B"
        )
        self.assertTrue(r1["accepted"])
        self.assertFalse(r2["accepted"])
        self.assertIn("DUPLICATE_EVIDENCE", r2["record"]["reason"])

    def test_low_info_gain_rumor_filtered(self) -> None:
        res = self.engine.evaluate_evidence(
            market=self.m0,
            direction="YES",
            source_tier="social_rumor",
            source_url="https://x.com/random/status/123",
            note="Random rumor",
            confidence=0.2,
        )
        self.assertFalse(res["accepted"])
        self.assertIn("LOW_INFO_GAIN", res["record"]["reason"])

    def test_delphi_three_per_market_quota_enforced(self) -> None:
        for i in range(3):
            r = self.engine.evaluate_evidence(
                market=self.m0,
                direction="YES",
                source_tier="onchain_telemetry",
                source_url=f"https://defillama.com/report/{i}",
                note=f"Unique evidence report #{i}",
            )
            self.assertTrue(r["accepted"])
        fourth = self.engine.evaluate_evidence(
            market=self.m0,
            direction="YES",
            source_tier="onchain_telemetry",
            source_url="https://defillama.com/report/99",
            note="Fourth report should exceed Delphi max 3/market cap",
        )
        self.assertFalse(fourth["accepted"])
        self.assertIn("MARKET_QUOTA_EXCEEDED", fourth["record"]["reason"])

    def test_low_liquidity_guardrail_blocks_thin_market(self) -> None:
        thin = dict(self.m0, id="thin-mkt", liquidity=5000.0)
        res = self.engine.evaluate_evidence(
            market=thin,
            direction="YES",
            source_tier="official_filing",
            source_url="https://sec.gov/filing/1",
            note="Official filing on thin market",
        )
        self.assertFalse(res["accepted"])
        self.assertIn("LOW_LIQUIDITY_GUARD", res["record"]["reason"])

    def test_quarter_kelly_respects_max_position_cap(self) -> None:
        self.engine.policy.max_position_pct = 3.5
        res = self.engine.evaluate_evidence(
            market=self.m1,
            direction="YES",
            source_tier="official_filing",
            source_url="https://solana.org/q4-report",
            note="Massive institutional TVL confirmation",
            confidence=1.0,
        )
        self.assertTrue(res["accepted"])
        self.assertLessEqual(res["record"]["kelly_pct"], 3.5)

    def test_delphi_ten_across_three_qualification_tracker(self) -> None:
        self.engine.policy.max_submissions_per_market = 4
        markets = [self.m0, self.m1, self.m2]
        for idx in range(10):
            m = markets[idx % 3]
            r = self.engine.evaluate_evidence(
                market=m,
                direction="YES",
                source_tier="official_filing",
                source_url=f"https://source{idx}.org/doc/{idx}",
                note=f"Independent primary evidence #{idx}",
            )
            self.assertTrue(r["accepted"])
        prog = self.engine.arena_progress()
        self.assertEqual(prog["accepted_submissions"], 10)
        self.assertEqual(prog["unique_markets"], 3)
        self.assertTrue(prog["qualified_for_delphi_pool"])

    def test_kl_divergence_and_delphi_payload_format(self) -> None:
        self.assertEqual(kl_divergence_bits(0.5, 0.5), 0.0)
        self.assertGreater(kl_divergence_bits(0.75, 0.5), 0.15)
        pkg = build_delphi_submission_payload("mkt-1", "Verified filing", ["https://fed.gov/1"])
        self.assertEqual(pkg["headers"]["X-Delphi-Mode"], "competition")
        self.assertEqual(pkg["body"]["market_id"], "mkt-1")


class TestOracleEdgeLiveHTTP(unittest.TestCase):
    def setUp(self) -> None:
        self.state = OracleAppState(enable_live_feeds=False)
        self.server = create_server("127.0.0.1", 0, state=self.state)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_http_state_and_mine_and_duplicate_block(self) -> None:
        with urllib.request.urlopen(f"{self.base_url}/api/state", timeout=5) as r:
            snap = json.loads(r.read().decode("utf-8"))
        self.assertEqual(len(snap["markets"]), 3)

        req1 = urllib.request.Request(
            f"{self.base_url}/api/evidence/mine",
            data=json.dumps({"scenario": "official-macro"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req1, timeout=5) as r1:
            res1 = json.loads(r1.read().decode("utf-8"))
        self.assertTrue(res1["accepted"])
        self.assertIn("delphi_payload", res1)

        req2 = urllib.request.Request(
            f"{self.base_url}/api/evidence/mine",
            data=json.dumps({"scenario": "duplicate-spam"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req2, timeout=5) as r2:
            res2 = json.loads(r2.read().decode("utf-8"))
        self.assertFalse(res2["accepted"])
        self.assertIn("DUPLICATE_EVIDENCE", res2["record"]["reason"])

    def test_http_policy_update_and_reset(self) -> None:
        req = urllib.request.Request(
            f"{self.base_url}/api/policy",
            data=json.dumps({"max_position_pct": 2.5, "min_info_gain_bits": 0.03}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            snap = json.loads(r.read().decode("utf-8"))
        self.assertEqual(snap["policy"]["max_position_pct"], 2.5)
        self.assertEqual(snap["policy"]["min_info_gain_bits"], 0.03)


if __name__ == "__main__":
    unittest.main()
