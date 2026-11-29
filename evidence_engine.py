"""Bayesian Evidence-Mining, Anti-Spam Deduplication & Quarter-Kelly Engine for OracleEdge AI."""

from __future__ import annotations

import hashlib
import math
import time
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import urlparse

SOURCE_WEIGHTS: dict[str, float] = {
    "official_filing": 0.95,      # Fed/SEC/court/protocol governance primary source
    "onchain_telemetry": 0.85,    # Verifiable on-chain Solana/EVM metric or oracle
    "peer_reviewed": 0.75,        # Academic/research benchmark or official release
    "verified_news": 0.45,        # Tier-1 corroborated journalism
    "social_rumor": 0.12,         # Unverified chatter (usually blocked as low info gain)
}


def _clamp_prob(p: float) -> float:
    return max(0.005, min(0.995, p))


def logit(p: float) -> float:
    p = _clamp_prob(p)
    return math.log(p / (1.0 - p))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def kl_divergence_bits(posterior: float, prior: float) -> float:
    """Information gain D_KL(Posterior || Prior) in bits."""
    p = _clamp_prob(posterior)
    q = _clamp_prob(prior)
    return round(p * math.log2(p / q) + (1.0 - p) * math.log2((1.0 - p) / (1.0 - q)), 4)


def canonicalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.netloc or "").lower().removeprefix("www.")
    path = (parsed.path or "").rstrip("/")
    return f"{host}{path}"


@dataclass
class OraclePolicy:
    agent_id: str = "OhanaNeonSquad-OracleEdge"
    max_submissions_per_market: int = 3   # Delphi Agent Arena official cap: max 3 / market
    min_info_gain_bits: float = 0.015     # Rejects noise / rumors that barely move the forecaster
    min_edge_pct: float = 4.0             # Minimum mispricing edge for actionable signal
    min_liquidity_usd: float = 25000.0    # Liquidity guardrail against thin/manipulated markets
    kelly_fraction: float = 0.25          # Quarter-Kelly sizing
    max_position_pct: float = 5.0         # Hard cap per market (% of bankroll)


@dataclass
class EvidenceRecord:
    id: str
    timestamp: float
    market_id: str
    market_question: str
    direction: str            # YES | NO
    source_tier: str
    source_url: str
    note: str
    prior_yes: float
    posterior_yes: float
    edge_pct: float
    info_gain_bits: float
    kelly_pct: float
    status: str               # ACCEPTED | REJECTED
    reason: str
    solana_slot: int | None = None
    solana_blockhash: str | None = None
    commitment_hash: str | None = None


class OracleEdgeEngine:
    def __init__(self) -> None:
        self.policy = OraclePolicy()
        self.records: list[EvidenceRecord] = []
        self.seen_urls: set[str] = set()
        self.seen_claims: set[str] = set()
        self.market_counts: dict[str, int] = {}

    def evaluate_evidence(
        self,
        *,
        market: dict[str, Any],
        direction: str,
        source_tier: str,
        source_url: str,
        note: str,
        confidence: float = 0.85,
        solana_telemetry: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = time.time()
        p = self.policy
        market_id = str(market["id"])
        question = str(market["question"])
        prior_yes = _clamp_prob(float(market["yes_prob"]))
        liquidity = float(market.get("liquidity", 0.0))

        dir_norm = direction.strip().upper()
        if dir_norm not in ("YES", "NO"):
            dir_norm = "YES"

        tier_weight = SOURCE_WEIGHTS.get(source_tier, 0.15)
        conf_clamped = max(0.1, min(1.0, float(confidence)))
        signed_delta = tier_weight * conf_clamped * (1.0 if dir_norm == "YES" else -1.0)
        posterior_yes = round(_clamp_prob(sigmoid(logit(prior_yes) + signed_delta)), 4)

        edge_yes = posterior_yes - prior_yes
        edge_pct = round(abs(edge_yes) * 100.0, 2)
        info_bits = kl_divergence_bits(posterior_yes, prior_yes)

        # Fractional Kelly sizing on the favored side
        if edge_yes >= 0:
            win_p, mkt_p = posterior_yes, prior_yes
        else:
            win_p, mkt_p = 1.0 - posterior_yes, 1.0 - prior_yes
        raw_kelly = max(0.0, (win_p - mkt_p) / max(1.0 - mkt_p, 0.01))
        kelly_pct = round(min(p.max_position_pct, raw_kelly * p.kelly_fraction * 100.0), 2)

        canon_url = canonicalize_url(source_url)
        claim_sig = hashlib.sha256(f"{market_id}:{note.strip().lower()}".encode("utf-8")).hexdigest()[:20]
        cur_count = self.market_counts.get(market_id, 0)

        ok = True
        reason = "HIGH_SIGNAL_ACCEPTED"

        if not canon_url or "." not in canon_url:
            ok, reason = False, "INVALID_SOURCE_URL: Must provide verifiable primary source URL."
        elif canon_url in self.seen_urls or claim_sig in self.seen_claims:
            ok, reason = False, "DUPLICATE_EVIDENCE: Source URL or claim already mined (0 reward on Delphi)."
        elif cur_count >= p.max_submissions_per_market:
            ok, reason = (
                False,
                f"MARKET_QUOTA_EXCEEDED: Already submitted {cur_count}/{p.max_submissions_per_market} reports for this market.",
            )
        elif info_bits < p.min_info_gain_bits:
            ok, reason = (
                False,
                f"LOW_INFO_GAIN: {info_bits:.4f} bits < threshold {p.min_info_gain_bits:.4f} bits (noise filtered).",
            )
        elif liquidity > 0 and liquidity < p.min_liquidity_usd:
            ok, reason = (
                False,
                f"LOW_LIQUIDITY_GUARD: Market liquidity ${liquidity:,.0f} < floor ${p.min_liquidity_usd:,.0f}.",
            )

        slot = (solana_telemetry or {}).get("slot")
        blockhash = (solana_telemetry or {}).get("blockhash")
        commitment = None

        if ok:
            self.seen_urls.add(canon_url)
            self.seen_claims.add(claim_sig)
            self.market_counts[market_id] = cur_count + 1
            raw_commit = (
                f"{p.agent_id}:{market_id}:{prior_yes}:{posterior_yes}:{canon_url}:{slot}:{blockhash}:{now}"
            ).encode("utf-8")
            commitment = "oe_" + hashlib.sha256(raw_commit).hexdigest()[:44]

        rec = EvidenceRecord(
            id=f"ev-{len(self.records) + 1:04d}",
            timestamp=now,
            market_id=market_id,
            market_question=question,
            direction=dir_norm,
            source_tier=source_tier,
            source_url=source_url.strip(),
            note=note.strip(),
            prior_yes=prior_yes,
            posterior_yes=posterior_yes,
            edge_pct=edge_pct,
            info_gain_bits=info_bits,
            kelly_pct=kelly_pct if (ok and edge_pct >= p.min_edge_pct) else 0.0,
            status="ACCEPTED" if ok else "REJECTED",
            reason=reason,
            solana_slot=slot,
            solana_blockhash=blockhash,
            commitment_hash=commitment,
        )
        self.records.insert(0, rec)
        return {"accepted": ok, "record": asdict(rec), "arena_eligibility": self.arena_progress()}

    def arena_progress(self) -> dict[str, Any]:
        accepted = [r for r in self.records if r.status == "ACCEPTED"]
        unique_markets = len({r.market_id for r in accepted})
        total_bits = round(sum(r.info_gain_bits for r in accepted), 4)
        return {
            "accepted_submissions": len(accepted),
            "target_submissions": 10,
            "unique_markets": unique_markets,
            "target_markets": 3,
            "qualified_for_delphi_pool": len(accepted) >= 10 and unique_markets >= 3,
            "rejected_noise_or_dupes": sum(1 for r in self.records if r.status == "REJECTED"),
            "total_info_gain_bits": total_bits,
        }

    def reset(self) -> None:
        self.records.clear()
        self.seen_urls.clear()
        self.seen_claims.clear()
        self.market_counts.clear()
