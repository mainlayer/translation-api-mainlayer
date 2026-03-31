"""Tests for the Translation API billing and endpoints."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

os.environ["MAINLAYER_DEV_MODE"] = "true"

from src.main import app  # noqa: E402

WALLET = "wallet_test_001"
HEADERS = {"X-Payer-Wallet": WALLET}


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Free endpoints
# ---------------------------------------------------------------------------


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_list_languages(client):
    resp = client.get("/languages")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] > 50
    codes = [lang["code"] for lang in body["languages"]]
    assert "en" in codes
    assert "fr" in codes
    assert "es" in codes


def test_pricing(client):
    resp = client.get("/pricing")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["tiers"]) == 3
    endpoints = {t["endpoint"] for t in body["tiers"]}
    assert "/translate" in endpoints
    assert "/translate/batch" in endpoints
    assert "/detect" in endpoints


# ---------------------------------------------------------------------------
# Payment gating
# ---------------------------------------------------------------------------


def test_translate_requires_wallet(client):
    resp = client.post(
        "/translate",
        json={"text": "hello", "source_lang": "en", "target_lang": "fr"},
    )
    assert resp.status_code == 402


def test_batch_requires_wallet(client):
    resp = client.post(
        "/translate/batch",
        json={"items": [{"text": "hello", "source_lang": "en", "target_lang": "fr"}]},
    )
    assert resp.status_code == 402


def test_detect_requires_wallet(client):
    resp = client.post("/detect", json={"text": "hello"})
    assert resp.status_code == 402


# ---------------------------------------------------------------------------
# Translation
# ---------------------------------------------------------------------------


def test_translate_single(client):
    resp = client.post(
        "/translate",
        json={"text": "Hello world", "source_lang": "en", "target_lang": "fr"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["source_lang"] == "en"
    assert body["target_lang"] == "fr"
    assert body["character_count"] == 11  # len("Hello world")
    assert body["cost_usd"] >= 0


def test_translate_same_language_returns_unchanged(client):
    text = "No translation needed."
    resp = client.post(
        "/translate",
        json={"text": text, "source_lang": "en", "target_lang": "en"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["translated_text"] == text


def test_translate_unsupported_language(client):
    resp = client.post(
        "/translate",
        json={"text": "Hello", "source_lang": "xx", "target_lang": "fr"},
        headers=HEADERS,
    )
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Billing calculation
# ---------------------------------------------------------------------------


def test_billing_cost_proportional_to_characters(client):
    short_text = "Hi"
    long_text = "Hello world, this is a much longer text for testing."

    short_resp = client.post(
        "/translate",
        json={"text": short_text, "source_lang": "en", "target_lang": "de"},
        headers=HEADERS,
    )
    long_resp = client.post(
        "/translate",
        json={"text": long_text, "source_lang": "en", "target_lang": "de"},
        headers=HEADERS,
    )

    assert short_resp.status_code == 200
    assert long_resp.status_code == 200

    short_cost = short_resp.json()["cost_usd"]
    long_cost = long_resp.json()["cost_usd"]
    assert long_cost > short_cost


# ---------------------------------------------------------------------------
# Batch translation
# ---------------------------------------------------------------------------


def test_batch_translate(client):
    resp = client.post(
        "/translate/batch",
        json={
            "items": [
                {"id": "a", "text": "Hello", "source_lang": "en", "target_lang": "fr"},
                {"id": "b", "text": "Goodbye", "source_lang": "en", "target_lang": "es"},
            ]
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["results"]) == 2
    assert body["total_characters"] == len("Hello") + len("Goodbye")
    assert body["cost_usd"] >= 0


def test_batch_empty_rejected(client):
    resp = client.post(
        "/translate/batch",
        json={"items": []},
        headers=HEADERS,
    )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------


def test_detect_english(client):
    resp = client.post(
        "/detect",
        json={"text": "The quick brown fox jumps over the lazy dog."},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["detected_language"] == "en"
    assert 0 <= body["confidence"] <= 1.0
    assert body["cost_usd"] >= 0


def test_detect_returns_alternatives(client):
    resp = client.post(
        "/detect",
        json={"text": "the quick brown fox"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert isinstance(resp.json()["alternatives"], list)
