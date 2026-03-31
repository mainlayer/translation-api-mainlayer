"""Example: batch translate multiple texts in a single API call.

Usage:
    PAYER_WALLET=wallet_... python examples/batch_translate.py
"""

import os

import httpx

BASE_URL = os.environ.get("TRANSLATION_API_URL", "http://localhost:8000")
WALLET = os.environ.get("PAYER_WALLET", "wallet_demo_001")

HEADERS = {"X-Payer-Wallet": WALLET}

BATCH_ITEMS = [
    {"id": "item-1", "text": "Good morning", "source_lang": "en", "target_lang": "fr"},
    {"id": "item-2", "text": "Good afternoon", "source_lang": "en", "target_lang": "es"},
    {"id": "item-3", "text": "Good evening", "source_lang": "en", "target_lang": "de"},
    {"id": "item-4", "text": "Good night", "source_lang": "en", "target_lang": "it"},
    {"id": "item-5", "text": "How are you?", "source_lang": "en", "target_lang": "pt"},
]


def main() -> None:
    print(f"Batch translating {len(BATCH_ITEMS)} texts...")

    resp = httpx.post(
        f"{BASE_URL}/translate/batch",
        json={"items": BATCH_ITEMS},
        headers=HEADERS,
        timeout=30,
    )

    if resp.status_code == 402:
        print("Payment required. Set PAYER_WALLET.")
        return

    resp.raise_for_status()
    data = resp.json()

    print(f"\nTotal characters : {data['total_characters']}")
    print(f"Total cost       : ${data['cost_usd']:.8f}")
    print(f"\nResults:")
    for result in data["results"]:
        item_id = result.get("id", "n/a")
        print(
            f"  [{item_id}] {result['source_lang']} -> {result['target_lang']}: "
            f"{result['translated_text']}"
        )


if __name__ == "__main__":
    main()
