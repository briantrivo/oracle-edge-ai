"""OracleEdge AI — Evidence-Mining & Bayesian Prediction Market Agent Server.

Built for:
- Delphi Agent Arena Competition: Evidence Mining (DoraHacks — $7,250)
- Solana Hackathon Dec 2026 — Prediction Markets Track

Zero required external dependencies (Python 3.10+ stdlib).
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from evidence_engine import OracleEdgeEngine
from market_feeds import (
    FALLBACK_MARKETS,
    build_delphi_submission_payload,
    fetch_live_polymarket,
    fetch_solana_devnet_telemetry,
)

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"

SAMPLE_SCENARIOS: dict[str, dict[str, Any]] = {
    "official-macro": {
        "label": "Mine Primary Official Filing (Expected: ACCEPT)",
        "direction": "NO",
        "source_tier": "official_filing",
        "source_url": "https://www.federalreserve.gov/monetarypolicy/fomcpresconf202612.htm",
        "note": "Primary FOMC minutes & Fed speakers signal pause bias with sticky core PCE above 2.6% target.",
        "confidence": 0.90,
    },
    "onchain-whale": {
        "label": "Mine Verifiable On-Chain Telemetry (Expected: ACCEPT)",
        "direction": "YES",
        "source_tier": "onchain_telemetry",
        "source_url": "https://defillama.com/chain/Solana?tvl=true&metric=stablecoins",
        "note": "Verified on-chain DEX liquidity and stablecoin net inflows accelerated +19.2% week-over-week.",
        "confidence": 0.88,
    },
    "duplicate-spam": {
        "label": "Submit Duplicate Recycled URL (Test Anti-Spam Guard)",
        "direction": "NO",
        "source_tier": "official_filing",
        "source_url": "https://www.federalreserve.gov/monetarypolicy/fomcpresconf202612.htm",
        "note": "Re-submitting same Federal Reserve URL — Delphi awards $0 for recycled evidence.",
        "confidence": 0.90,
    },
    "unverified-rumor": {
        "label": "Submit Unverified Social Rumor (Test Info-Gain Filter)",
        "direction": "YES",
        "source_tier": "social_rumor",
        "source_url": "https://x.com/anonymous-rumor-account/status/999999",
        "note": "Unverified rumor post with weak information signal.",
        "confidence": 0.25,
    },
}


class OracleAppState:
    def __init__(self, enable_live_feeds: bool = True) -> None:
        self._lock = threading.Lock()
        self.enable_live_feeds = enable_live_feeds
        self.engine = OracleEdgeEngine()
        self._markets_cache: dict[str, Any] = {"connected": False, "source": "fallback", "markets": list(FALLBACK_MARKETS)}
        self._markets_at: float = 0.0
        self._solana_cache: dict[str, Any] = {"connected": False, "slot": None, "blockhash": None}
        self._solana_at: float = 0.0

    def get_markets_feed(self, force: bool = False) -> dict[str, Any]:
        if not self.enable_live_feeds:
            return {"connected": False, "source": "offline-test", "markets": list(FALLBACK_MARKETS)}
        now = time.time()
        if force or (now - self._markets_at > 30.0):
            self._markets_cache = fetch_live_polymarket(limit=8, timeout=5.0)
            self._markets_at = now
        return self._markets_cache

    def get_solana_info(self, force: bool = False) -> dict[str, Any]:
        if not self.enable_live_feeds:
            return {"connected": False, "mode": "offline-test", "slot": None, "blockhash": None}
        now = time.time()
        if force or (now - self._solana_at > 15.0):
            self._solana_cache = fetch_solana_devnet_telemetry(timeout=4.0)
            self._solana_at = now
        return self._solana_cache

    def find_market(self, market_id: str | None = None) -> dict[str, Any]:
        feed = self.get_markets_feed()
        markets = feed.get("markets") or FALLBACK_MARKETS
        if market_id:
            for m in markets:
                if str(m["id"]) == str(market_id):
                    return m
        return markets[0]

    def snapshot(self) -> dict[str, Any]:
        feed = self.get_markets_feed()
        sol = self.get_solana_info()
        with self._lock:
            return {
                "polymarket": {
                    "connected": feed.get("connected", False),
                    "source": feed.get("source"),
                    "latency_ms": feed.get("latency_ms"),
                    "count": len(feed.get("markets", [])),
                },
                "solana": sol,
                "policy": asdict(self.engine.policy),
                "arena": self.engine.arena_progress(),
                "markets": feed.get("markets", []),
                "records": [asdict(r) for r in self.engine.records[:40]],
                "scenarios": SAMPLE_SCENARIOS,
            }


STATE = OracleAppState()


class OracleHandler(BaseHTTPRequestHandler):
    state_ref: OracleAppState = STATE

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        st = self.state_ref

        if path in ("/", "/index.html"):
            html = (WEB_DIR / "index.html").read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/state":
            self._send_json(HTTPStatus.OK, st.snapshot())
            return

        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {"polymarket": st.get_markets_feed(force=True)["connected"], "solana": st.get_solana_info(force=True)},
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        body = self._read_json()
        st = self.state_ref

        if path == "/api/evidence/mine":
            scenario_key = body.get("scenario")
            if scenario_key and scenario_key in SAMPLE_SCENARIOS:
                sc = SAMPLE_SCENARIOS[scenario_key]
                direction = sc["direction"]
                source_tier = sc["source_tier"]
                source_url = sc["source_url"]
                note = sc["note"]
                confidence = sc["confidence"]
            else:
                direction = str(body.get("direction", "YES"))
                source_tier = str(body.get("source_tier", "official_filing"))
                source_url = str(body.get("source_url", ""))
                note = str(body.get("note", ""))
                confidence = float(body.get("confidence", 0.85))

            market = st.find_market(body.get("market_id"))
            sol = st.get_solana_info()
            with st._lock:
                res = st.engine.evaluate_evidence(
                    market=market,
                    direction=direction,
                    source_tier=source_tier,
                    source_url=source_url,
                    note=note,
                    confidence=confidence,
                    solana_telemetry=sol,
                )
            delphi_pkg = build_delphi_submission_payload(
                market_id=str(market["id"]),
                note=note,
                reference_links=[source_url] if source_url else [],
                agent_id=st.engine.policy.agent_id,
            )
            res["delphi_payload"] = delphi_pkg
            res["state"] = st.snapshot()
            self._send_json(HTTPStatus.OK, res)
            return

        if path == "/api/policy":
            with st._lock:
                if "max_submissions_per_market" in body:
                    st.engine.policy.max_submissions_per_market = max(1, int(body["max_submissions_per_market"]))
                if "min_info_gain_bits" in body:
                    st.engine.policy.min_info_gain_bits = max(0.001, float(body["min_info_gain_bits"]))
                if "min_edge_pct" in body:
                    st.engine.policy.min_edge_pct = max(0.5, float(body["min_edge_pct"]))
                if "max_position_pct" in body:
                    st.engine.policy.max_position_pct = max(0.5, min(25.0, float(body["max_position_pct"])))
            self._send_json(HTTPStatus.OK, st.snapshot())
            return

        if path == "/api/reset":
            with st._lock:
                st.engine.reset()
            self._send_json(HTTPStatus.OK, st.snapshot())
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})


def create_server(host: str = "127.0.0.1", port: int = 8405, state: OracleAppState | None = None) -> ThreadingHTTPServer:
    handler_cls = type("BoundOracleHandler", (OracleHandler,), {"state_ref": state or STATE})
    return ThreadingHTTPServer((host, port), handler_cls)


def run_server(host: str = "127.0.0.1", port: int = 8405) -> None:
    srv = create_server(host, port)
    print(f"OracleEdge AI running at http://{host}:{port}")
    srv.serve_forever()


if __name__ == "__main__":
    run_server()
