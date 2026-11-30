# OracleEdge AI — Evidence-Mining & Bayesian Prediction Market Agent

**Live Interactive Browser Sandbox (GitHub Pages):** `https://briantrivo.github.io/oracle-edge-ai/`  
**Demo Video (1080p Walkthrough):** `https://youtu.be/eqwmRhSRNkY`  
**DoraHacks BUIDL:** `https://dorahacks.io/build/52392`  
**Live Data & On-Chain Feeds:**
- **Polymarket Gamma Public API** (`https://gamma-api.polymarket.com/markets`) — live active binary market odds, 24h volume & liquidity
- **Solana Devnet JSON-RPC** (`https://api.devnet.solana.com`) — live slot & blockhash forecast commitment anchoring
- **Delphi Agent Arena Adapter** (`https://api.delphi.fyi/evidence`) — competition-formatted headers (`X-Delphi-Mode: competition`), anti-spam deduplication & 3-per-market quota enforcement

Built for:
1. **Delphi · Agent Arena Competition: Evidence Mining** (DoraHacks — `$7,250` prize pool, Dec 2026)
2. **Solana Foundation Hackathon (Dec 2026) — Prediction Markets Track**

---

## The Problem
AI prediction-market agents fail in production for two reasons:
1. **Recycled Noise & Spam:** On evidence-mining markets like **Delphi**, repeating an already-known article or posting weak social rumors yields `$0` reward and wastes the 3-submission-per-market quota.
2. **Over-Betting & Unaudited Forecasts:** Autonomous trading agents frequently over-allocate capital on thin liquidity or low-edge signals without verifiable pre-resolution timestamps.

## The Solution: OracleEdge AI
**OracleEdge AI** combines a deterministic **Evidence-Mining Firewall** with **Bayesian Probability Updating** and **Solana Devnet Proof-of-Forecast Anchoring**:

1. **Canonical URL & Claim Deduplicator:** Automatically blocks duplicate or already-mined URLs (`DUPLICATE_EVIDENCE`) before hitting the Delphi API.
2. **Delphi Competition Quota Guard:** Enforces the official `max 3 submissions / market` cap and tracks live eligibility progress (`>= 10 judged submissions across >= 3 markets`).
3. **Bayesian Log-Odds & KL Divergence Filter:** Scores evidence by source tier (`official_filing`, `onchain_telemetry`, `peer_reviewed`, `verified_news`, `social_rumor`), updates implied market odds via log-odds Bayes, and rejects low-information noise (`KL < 0.015 bits`).
4. **Fractional Quarter-Kelly & Liquidity Guardrail:** Sizes directional edge using conservative Quarter-Kelly capped at `5%` max bankroll and blocks thin markets below `$25,000` liquidity.
5. **Solana Devnet Forecast Commitments:** Anchors every accepted evidence drop & posterior forecast with a SHA-256 commitment hash tied to the live Solana Devnet slot & blockhash.

---

## Quickstart (Zero Required Dependencies — Python 3.10+)

```bash
# 1. Run automated unit & live HTTP E2E tests (10 tests)
python -m unittest discover -s tests -v

# 2. Start OracleEdge AI Server & Live Control Center
python server.py
# Open http://127.0.0.1:8405
```

## License
MIT © 2026 Brian Vo (`OhanaNeonSquad`)
