"""Render a crisp 1920x1080 narrated demo video for OracleEdge AI using live Playwright captures."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server import OracleAppState, create_server  # noqa: E402

DEMO_DIR = ROOT / "demo"
FRAMES_DIR = DEMO_DIR / "frames"
AUDIO_DIR = DEMO_DIR / "audio"
OUTPUT_MP4 = DEMO_DIR / "oracle_edge_demo_1080p.mp4"
VOICE = "en-US-AndrewNeural"
W, H = 1920, 1080

SCENES = [
    {
        "id": "01_intro",
        "tag": "01 / 05  •  LIVE PREDICTION MARKET SCANNER & SOLANA DEVNET",
        "title": "OracleEdge AI: Evidence-Mining & Bayesian Prediction Market Agent",
        "subtitle": "Connects live to Polymarket Gamma API & Solana Devnet RPC for Delphi Agent Arena & Solana Prediction Markets.",
        "narration": (
            "Prediction market AI agents fail for two reasons: they spam recycled news that earns zero reward on Delphi, "
            "and they over-bet thin markets without auditable forecasts. "
            "Meet OracleEdge AI: an evidence-mining and Bayesian probability-edge agent pulling live binary market odds "
            "from Polymarket and anchoring every forecast commitment to live Solana Devnet slots."
        ),
    },
    {
        "id": "02_accept",
        "tag": "02 / 05  •  BAYESIAN LOG-ODDS & QUARTER-KELLY SIZING",
        "title": "High-Signal Primary Evidence Accepted & Anchored to Solana Devnet",
        "subtitle": "Primary Official Filing + On-Chain Telemetry update posterior odds, KL info gain & Quarter-Kelly sizing.",
        "narration": (
            "When OracleEdge mines a primary official filing or verifiable on-chain telemetry report, "
            "it updates the market's prior probability using Bayesian log-odds, computes exact KL divergence information gain in bits, "
            "sizes directional edge with conservative Quarter-Kelly capped at five percent, "
            "and generates a Solana Devnet SHA-256 commitment hash plus competition-formatted Delphi API headers."
        ),
    },
    {
        "id": "03_filter",
        "tag": "03 / 05  •  ANTI-SPAM DEDUPLICATION & NOISE FILTER",
        "title": "Blocking Duplicate URLs & Low-Signal Social Rumors Automatically",
        "subtitle": "Recycled URLs return DUPLICATE_EVIDENCE; unverified chatter fails the KL Divergence info-gain threshold.",
        "narration": (
            "On Delphi Agent Arena, repeating an already submitted link earns zero USDC and wastes your three-submission per-market quota. "
            "Watch OracleEdge block a recycled Federal Reserve link via canonical URL deduplication, "
            "and reject an unverified social rumor because its KL information gain falls below the noise threshold."
        ),
    },
    {
        "id": "04_multimarket",
        "tag": "04 / 05  •  DELPHI ARENA QUOTA TRACKER (10 SUBS / 3+ MARKETS)",
        "title": "Cross-Market Evidence Mining & Auditable On-Chain Commitment Ledger",
        "subtitle": "Tracks unique markets mined, total KL bits contributed, and per-market quota compliance in real time.",
        "narration": (
            "Switching across live Polymarket markets, OracleEdge tracks unique markets mined, cumulative information gain in bits, "
            "and progress toward Delphi Agent Arena's ten-submission, three-market qualification threshold — "
            "while logging every accepted and rejected attempt in a transparent audit ledger."
        ),
    },
    {
        "id": "05_outro",
        "tag": "05 / 05  •  ZERO DEPENDENCIES  •  10 / 10 TESTS PASSING",
        "title": "Try OracleEdge AI Live in Your Browser or Run Locally in 10 Seconds",
        "subtitle": "github.com/briantrivo/oracle-edge-ai  •  briantrivo.github.io/oracle-edge-ai",
        "narration": (
            "OracleEdge AI ships with zero required Python dependencies, ten passing unit and live HTTP end-to-end tests, "
            "a ready-to-plug Delphi competition payload exporter, and a live zero-setup browser sandbox "
            "at briantrivo.github.io/oracle-edge-ai. Thank you for watching!"
        ),
    },
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def capture_shots(base_url: str) -> dict[str, Path]:
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    shots: dict[str, Path] = {}
    with sync_playwright() as p:
        browser = None
        for ch in ("chrome", "msedge", None):
            try:
                browser = p.chromium.launch(headless=True, **({"channel": ch} if ch else {}))
                break
            except Exception:
                continue
        if browser is None:
            raise RuntimeError("No Chromium/Chrome/Edge browser found.")
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.25)
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_timeout(1600)

        p1 = FRAMES_DIR / "raw_01_intro.png"
        page.screenshot(path=str(p1))
        shots["01_intro"] = p1

        # Accept primary filing + onchain telemetry on market 0
        page.locator("button.sim-btn").nth(0).click()
        page.wait_for_timeout(900)
        page.locator("button.sim-btn").nth(1).click()
        page.wait_for_timeout(900)
        p2 = FRAMES_DIR / "raw_02_accept.png"
        page.screenshot(path=str(p2))
        shots["02_accept"] = p2

        # Duplicate + Rumor blocks
        page.locator("button.sim-btn").nth(2).click()
        page.wait_for_timeout(800)
        page.locator("button.sim-btn").nth(3).click()
        page.wait_for_timeout(800)
        p3 = FRAMES_DIR / "raw_03_filter.png"
        page.screenshot(path=str(p3))
        shots["03_filter"] = p3

        # Switch to market 2 and scroll to show Audit Ledger
        if page.locator("button.mkt-item").count() >= 2:
            page.locator("button.mkt-item").nth(1).click()
            page.wait_for_timeout(600)
        page.evaluate("window.scrollTo(0, 320)")
        page.wait_for_timeout(500)
        p4 = FRAMES_DIR / "raw_04_multimarket.png"
        page.screenshot(path=str(p4))
        shots["04_multimarket"] = p4

        browser.close()
    return shots


def compose_slide(sc: dict[str, str], shot_path: Path | None, out_path: Path) -> None:
    img = Image.new("RGB", (W, H), (8, 12, 22))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 118], fill=(14, 20, 36))
    draw.line([0, 118, W, 118], fill=(38, 52, 86), width=2)

    f_tag = load_font(20, bold=True)
    f_title = load_font(34, bold=True)
    f_sub = load_font(22, bold=False)
    f_big = load_font(46, bold=True)
    f_med = load_font(27, bold=True)
    f_mono = load_font(23, bold=False)

    draw.text((54, 18), sc["tag"], fill=(20, 241, 149), font=f_tag)
    draw.text((54, 52), sc["title"], fill=(238, 242, 255), font=f_title)

    if shot_path and shot_path.exists():
        shot = Image.open(shot_path).convert("RGB")
        max_w, max_h = W - 108, H - 252
        scale = min(max_w / shot.width, max_h / shot.height)
        nw, nh = int(shot.width * scale), int(shot.height * scale)
        resized = shot.resize((nw, nh), Image.Resampling.LANCZOS)
        x0, y0 = (W - nw) // 2, 136 + (max_h - nh) // 2
        draw.rounded_rectangle([x0 - 4, y0 - 4, x0 + nw + 4, y0 + nh + 4], radius=14, outline=(56, 189, 248), width=3)
        img.paste(resized, (x0, y0))
    else:
        draw.rounded_rectangle([80, 160, W - 80, H - 140], radius=24, fill=(17, 23, 42), outline=(36, 46, 77), width=3)
        draw.text((130, 205), "OracleEdge AI — Built for Delphi Arena & Solana", fill=(20, 241, 149), font=f_big)
        bullets = [
            "1. Live Binary Market Odds: Direct Polymarket Gamma API Feed (24h Volume & Liquidity)",
            "2. Evidence-Mining Guard: Canonical URL Deduplication & Delphi 3/Market Quota Enforcement",
            "3. Quantitative Math: Bayesian Log-Odds Update, KL Info Gain (Bits) & Quarter-Kelly Cap",
            "4. On-Chain Attestation: Live Solana Devnet Slot & SHA-256 Proof-of-Forecast Hash",
            "5. Zero Required Python Deps  •  10 / 10 Automated Unit & Live HTTP E2E Tests PASSED",
        ]
        y = 305
        for b in bullets:
            draw.rounded_rectangle([130, y, W - 130, y + 66], radius=12, fill=(11, 16, 30), outline=(45, 62, 100), width=2)
            draw.text((158, y + 17), b, fill=(232, 238, 255), font=f_med)
            y += 84
        draw.rounded_rectangle([130, 748, W - 130, 888], radius=16, fill=(14, 25, 48), outline=(56, 189, 248), width=3)
        draw.text((160, 772), "GitHub Repo:   https://github.com/briantrivo/oracle-edge-ai", fill=(238, 242, 255), font=f_mono)
        draw.text((160, 822), "Live Sandbox:  https://briantrivo.github.io/oracle-edge-ai/", fill=(20, 241, 149), font=f_mono)

    draw.rectangle([0, H - 96, W, H], fill=(12, 18, 33))
    draw.line([0, H - 96, W, H - 96], fill=(38, 52, 86), width=2)
    draw.text((54, H - 64), sc["subtitle"], fill=(215, 224, 248), font=f_sub)
    img.save(out_path)


async def gen_audio() -> dict[str, Path]:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}
    for sc in SCENES:
        mp3 = AUDIO_DIR / f"{sc['id']}.mp3"
        await edge_tts.Communicate(sc["narration"], VOICE, rate="+3%").save(str(mp3))
        out[sc["id"]] = mp3
    return out


def probe_dur(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            text=True,
        ).strip()
    )


def render(slides: dict[str, Path], audios: dict[str, Path]) -> float:
    segs: list[Path] = []
    for sc in SCENES:
        sid = sc["id"]
        dur = probe_dur(audios[sid]) + 0.65
        seg = FRAMES_DIR / f"seg_{sid}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", str(slides[sid]), "-i", str(audios[sid]),
                "-c:v", "libx264", "-tune", "stillimage", "-r", "30", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.2f}", "-shortest", str(seg),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        segs.append(seg)
    concat = FRAMES_DIR / "concat.txt"
    concat.write_text("\n".join(f"file '{p.as_posix()}'" for p in segs), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", "-movflags", "+faststart", str(OUTPUT_MP4)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return round(probe_dur(OUTPUT_MP4), 2)


def main() -> None:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    state = OracleAppState(enable_live_feeds=True)
    srv = create_server("127.0.0.1", 0, state=state)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    time.sleep(0.4)
    try:
        shots = capture_shots(f"http://127.0.0.1:{port}")
    finally:
        srv.shutdown()
        srv.server_close()

    slides = {}
    for sc in SCENES:
        p = FRAMES_DIR / f"slide_{sc['id']}.png"
        compose_slide(sc, shots.get(sc["id"]), p)
        slides[sc["id"]] = p

    audios = asyncio.run(gen_audio())
    total = render(slides, audios)
    print(json.dumps({"output": str(OUTPUT_MP4), "duration_sec": total, "size_mb": round(OUTPUT_MP4.stat().st_size / 1048576, 2)}, indent=2))


if __name__ == "__main__":
    main()
