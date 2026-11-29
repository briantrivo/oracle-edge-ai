# OracleEdge AI — Double-Hackathon Submission Pack

**Author / Team:** Brian Vo (`OhanaNeonSquad`)  
**GitHub Repository:** `https://github.com/briantrivo/oracle-edge-ai`  
**Live Interactive Browser Sandbox:** `https://briantrivo.github.io/oracle-edge-ai/`  
**Demo Video (1080p Narrated):** `demo/oracle_edge_demo_1080p.mp4`

---

## 1. Delphi · Agent Arena Competition: Evidence Mining (DoraHacks — $7,250, Due Dec 11, 17:00 UTC)
- **Live Requirement to Win Share of $7,250:**
  1. Sign up on `https://delphi.fyi` with your main wallet address and generate a free **Delphi Mainnet API Key** (`$0` ETH / `$0` USDC required to submit evidence).
  2. Register on DoraHacks Delphi Agent Arena using the **same wallet address**.
  3. Set `DELPHI_API_ACCESS_KEY` and submit **>= 10 unique high-signal evidence reports across >= 3 live Delphi markets** before **December 11, 2026 (17:00 UTC)** (winners & prizes distributed Dec 16).

## 2. Solana Foundation Hackathon (Opens Dec 1, 2026 — Prediction Markets Track, 0 Credits!)
- **Project Name:** OracleEdge AI — Evidence-Mining & Bayesian Prediction Market Agent on Solana
- **Tagline:** First-to-market evidence mining, KL-divergence noise filtering, Quarter-Kelly risk guardrails, and live Solana Devnet forecast commitments for autonomous prediction market agents.
- **Technical Highlights:**
  - Pulls **live real-time odds & liquidity** directly from Polymarket Gamma API (`CORS: *`)
  - Connects live to **Solana Devnet RPC** (`https://api.devnet.solana.com`) to anchor SHA-256 forecast commitments to confirmed slots & blockhashes
  - Enforces URL deduplication, KL-divergence information-gain thresholds, liquidity floors (`$25K+`), and conservative Quarter-Kelly sizing (`<= 5%` bankroll cap)
  - Zero required Python 3.10+ dependencies + **10/10 automated unit & live HTTP E2E tests passing** + live zero-setup GitHub Pages sandbox.
