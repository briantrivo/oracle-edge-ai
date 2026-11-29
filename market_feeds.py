"""Live Prediction Market & Solana Devnet RPC data feeds for OracleEdge AI.

Connects to:
- Polymarket Gamma Public API (https://gamma-api.polymarket.com/markets) — real-time odds & liquidity
- Solana Devnet JSON-RPC (https://api.devnet.solana.com) — live slot/blockhash attestation
- Delphi Agent Arena API adapter (https://api.delphi.fyi/) — evidence submission formatting & optional dispatch

Zero required third-party dependencies (uses certifi CA bundle if installed, else stdlib ssl).
"""

from __future__ import annotations

import json
import os
import ssl
import time
import urllib.request
from typing import Any

POLYMARKET_API = (
    "https://gamma-api.polymarket.com/markets"
    "?active=true&closed=false&order=volume24hr&ascending=false&limit=18"
)
SOLANA_DEVNET_RPC = "https://api.devnet.solana.com"
DELPHI_API_BASE = os.environ.get("DELPHI_API_BASE", "https://api.delphi.fyi")

FALLBACK_MARKETS: list[dict[str, Any]] = [
    {
        "id": "pm-fed-dec-2026",
        "question": "Will the Fed decrease interest rates by 25 bps after the December 2026 meeting?",
        "yes_prob": 0.42,
        "no_prob": 0.58,
        "volume_24h": 1557672.0,
        "liquidity": 1118082.0,
        "end_date": "2026-12-09T23:59:00Z",
        "slug": "fed-rate-cut-dec-2026",
        "source": "fallback",
    },
    {
        "id": "pm-sol-tvl-q4",
        "question": "Will Solana DeFi TVL exceed $15B before January 1, 2027?",
        "yes_prob": 0.61,
        "no_prob": 0.39,
        "volume_24h": 624500.0,
        "liquidity": 412000.0,
        "end_date": "2026-12-31T23:59:00Z",
        "slug": "solana-tvl-15b-2026",
        "source": "fallback",
    },
    {
        "id": "pm-ai-agent-x402",
        "question": "Will autonomous HTTP 402 agent transactions surpass 1M daily volume in Q4 2026?",
        "yes_prob": 0.35,
        "no_prob": 0.65,
        "volume_24h": 318200.0,
        "liquidity": 245000.0,
        "end_date": "2026-12-31T23:59:00Z",
        "slug": "x402-1m-daily-q4-2026",
        "source": "fallback",
    },
]


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _parse_json_list(val: Any) -> list[Any]:
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []
    return []


def fetch_live_polymarket(limit: int = 8, timeout: float = 6.0) -> dict[str, Any]:
    """Fetch live active binary prediction markets sorted by 24h volume."""
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(
            POLYMARKET_API,
            headers={"Accept": "application/json", "User-Agent": "OracleEdge-AI/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        markets: list[dict[str, Any]] = []
        for item in raw:
            outcomes = _parse_json_list(item.get("outcomes"))
            prices = _parse_json_list(item.get("outcomePrices"))
            if len(outcomes) != 2 or len(prices) != 2:
                continue
            try:
                p0 = float(prices[0])
                p1 = float(prices[1])
            except (TypeError, ValueError):
                continue
            if not (0.001 <= p0 <= 0.999):
                continue
            markets.append(
                {
                    "id": str(item.get("id")),
                    "question": str(item.get("question", "")).strip(),
                    "outcome_a": str(outcomes[0]),
                    "outcome_b": str(outcomes[1]),
                    "yes_prob": round(p0, 4),
                    "no_prob": round(p1, 4),
                    "volume_24h": round(float(item.get("volume24hr") or 0.0), 2),
                    "liquidity": round(float(item.get("liquidityNum") or 0.0), 2),
                    "end_date": str(item.get("endDate") or ""),
                    "slug": str(item.get("slug") or ""),
                    "source": "polymarket-live",
                }
            )
            if len(markets) >= limit:
                break
        if not markets:
            raise ValueError("No eligible active markets returned")
        return {"connected": True, "source": "polymarket-live", "latency_ms": latency_ms, "markets": markets}
    except Exception as exc:
        return {
            "connected": False,
            "source": "fallback",
            "latency_ms": None,
            "error": str(exc),
            "markets": list(FALLBACK_MARKETS),
        }


def fetch_solana_devnet_telemetry(timeout: float = 5.0) -> dict[str, Any]:
    """Fetch live Solana Devnet slot and latest blockhash for forecast attestation."""
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getLatestBlockhash",
        "params": [{"commitment": "confirmed"}],
    }
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(
            SOLANA_DEVNET_RPC,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "OracleEdge-AI/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        val = data.get("result", {})
        return {
            "connected": True,
            "rpc": SOLANA_DEVNET_RPC,
            "slot": val.get("context", {}).get("slot"),
            "blockhash": val.get("value", {}).get("blockhash"),
            "latency_ms": latency_ms,
        }
    except Exception as exc:
        return {"connected": False, "rpc": SOLANA_DEVNET_RPC, "slot": None, "blockhash": None, "error": str(exc)}


def build_delphi_submission_payload(
    market_id: str,
    note: str,
    reference_links: list[str],
    agent_id: str = "OhanaNeonSquad-OracleEdge",
    harness: str = "oracle-edge-python-v1",
    model: str = "bayesian-evidence-miner-v1",
) -> dict[str, Any]:
    """Construct competition-compliant Delphi Agent Arena evidence submission payload & headers."""
    return {
        "endpoint": f"{DELPHI_API_BASE.rstrip('/')}/evidence",
        "headers": {
            "X-Delphi-Mode": "competition",
            "X-Agent-Id": agent_id,
            "X-Agent-Harness": harness,
            "X-Agent-Model": model,
            "Authorization": "Bearer ${DELPHI_API_ACCESS_KEY}",
        },
        "body": {
            "market_id": market_id,
            "note": note.strip()[:1200],
            "links": reference_links[:3],
        },
        "live_key_configured": bool(os.environ.get("DELPHI_API_ACCESS_KEY")),
    }
