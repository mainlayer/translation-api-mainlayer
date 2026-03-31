"""Example: translate text via the Translation API.

Usage:
    PAYER_WALLET=wallet_... python examples/translate_text.py
"""

import os

import httpx

BASE_URL = os.environ.get("TRANSLATION_API_URL", "http://localhost:8000")
WALLET = os.environ.get("PAYER_WALLET", "wallet_demo_001")

HEADERS = {"X-Payer-Wallet": WALLET}

SAMPLES = [
    ("Hello, world! This is a test of the translation API.", "en", "fr"),
    ("The quick brown fox jumps over the lazy dog.", "en", "es"),
    ("Artificial intelligence is transforming every industry.", "en", "de"),
]


def detect(text: str) -> None:
    resp = httpx.post(
        f"{BASE_URL}/detect",
        json={"text": text},
        headers=HEADERS,
        timeout=10,
    )
    if resp.status_code == 402:
        print("  Payment required. Set PAYER_WALLET.")
        return
    resp.raise_for_status()
    data = resp.json()
    print(f"  Detected: {data['detected_language']} ({data['language_name']}, confidence={data['confidence']:.0%})")
    print(f"  Cost    : ${data['cost_usd']:.8f}")


def translate(text: str, source: str, target: str) -> None:
    resp = httpx.post(
        f"{BASE_URL}/translate",
        json={"text": text, "source_lang": source, "target_lang": target},
        headers=HEADERS,
        timeout=10,
    )
    if resp.status_code == 402:
        print("  Payment required. Set PAYER_WALLET.")
        return
    resp.raise_for_status()
    data = resp.json()
    print(f"  [{source} -> {target}] {data['translated_text']}")
    print(f"  Characters: {data['character_count']}  Cost: ${data['cost_usd']:.8f}")


def main() -> None:
    print("=== Language Detection ===")
    detect("Bonjour le monde, comment allez-vous?")

    print("\n=== Single Translation ===")
    for text, src, tgt in SAMPLES:
        print(f"\nOriginal ({src}): {text}")
        translate(text, src, tgt)

    print("\n=== Pricing ===")
    resp = httpx.get(f"{BASE_URL}/pricing", timeout=5)
    resp.raise_for_status()
    for tier in resp.json()["tiers"]:
        print(f"  {tier['endpoint']:25s} ${tier['price_usd']:.8f} {tier['unit']}")


if __name__ == "__main__":
    main()
