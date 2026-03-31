"""
Mainlayer billing integration.

Mainlayer is a pay-per-use billing platform for AI APIs.
Base URL: https://api.mainlayer.xyz
Authentication: Bearer token via the MAINLAYER_API_KEY environment variable.

This module exposes two public helpers:
    - charge()          — deduct a fee from a payer wallet, returns a receipt
    - verify_wallet()   — confirm a wallet ID is syntactically valid before billing
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)

MAINLAYER_BASE_URL = os.environ.get("MAINLAYER_BASE_URL", "https://api.mainlayer.xyz")
MAINLAYER_API_KEY = os.environ.get("MAINLAYER_API_KEY", "")
REQUEST_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class ChargeReceipt:
    """Returned by charge() on success."""
    charge_id: str
    amount_usd: float
    wallet_id: str
    description: str
    status: str  # "success" | "pending"


class MainlayerError(Exception):
    """Raised when the Mainlayer API returns an error."""
    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class WalletNotFoundError(MainlayerError):
    """Raised when the payer wallet is not found or invalid."""


class InsufficientFundsError(MainlayerError):
    """Raised when the wallet does not have enough balance."""


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_headers() -> dict[str, str]:
    if not MAINLAYER_API_KEY:
        raise MainlayerError(
            "MAINLAYER_API_KEY environment variable is not set. "
            "Set it to your Mainlayer API key before starting the server."
        )
    return {
        "Authorization": f"Bearer {MAINLAYER_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _raise_for_mainlayer_error(response: httpx.Response) -> None:
    """Translate Mainlayer HTTP error responses into typed exceptions."""
    if response.status_code == 200:
        return

    try:
        body: dict[str, Any] = response.json()
    except Exception:
        body = {}

    error_msg = body.get("error") or body.get("message") or response.text or "Unknown error"

    if response.status_code == 404:
        raise WalletNotFoundError(f"Wallet not found: {error_msg}", status_code=404)
    if response.status_code == 402:
        raise InsufficientFundsError(
            f"Insufficient funds: {error_msg}", status_code=402
        )
    if response.status_code == 401:
        raise MainlayerError(
            "Invalid or missing Mainlayer API key.", status_code=401
        )
    raise MainlayerError(
        f"Mainlayer API error ({response.status_code}): {error_msg}",
        status_code=response.status_code,
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def charge(
    *,
    wallet_id: str,
    amount_usd: float,
    description: str,
    metadata: dict[str, Any] | None = None,
) -> ChargeReceipt:
    """
    Deduct *amount_usd* from *wallet_id* via the Mainlayer billing API.

    Args:
        wallet_id:   The payer's Mainlayer wallet identifier (from X-Payer-Wallet header).
        amount_usd:  Amount to charge, in US dollars (e.g. 0.0005).
        description: Human-readable description shown on the payer's statement.
        metadata:    Optional dict of extra key/value pairs attached to the charge.

    Returns:
        A ChargeReceipt with the charge ID and confirmed amount.

    Raises:
        WalletNotFoundError:    Wallet does not exist.
        InsufficientFundsError: Wallet balance is too low.
        MainlayerError:         Any other Mainlayer API problem.
        httpx.TimeoutException: Network timeout.
    """
    payload: dict[str, Any] = {
        "wallet_id": wallet_id,
        "amount": round(amount_usd, 10),
        "currency": "USD",
        "description": description,
    }
    if metadata:
        payload["metadata"] = metadata

    logger.debug(
        "Charging wallet %s for %.8f USD: %s", wallet_id, amount_usd, description
    )

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = client.post(
                f"{MAINLAYER_BASE_URL}/v1/charges",
                headers=_build_headers(),
                json=payload,
            )
    except httpx.TimeoutException as exc:
        raise MainlayerError("Mainlayer API timed out. Please retry.") from exc
    except httpx.RequestError as exc:
        raise MainlayerError(f"Network error contacting Mainlayer: {exc}") from exc

    _raise_for_mainlayer_error(response)

    data: dict[str, Any] = response.json()
    return ChargeReceipt(
        charge_id=data.get("charge_id") or data.get("id") or "unknown",
        amount_usd=float(data.get("amount", amount_usd)),
        wallet_id=wallet_id,
        description=description,
        status=data.get("status", "success"),
    )


def verify_wallet(wallet_id: str) -> bool:
    """
    Confirm that *wallet_id* exists and is active.

    Returns True if valid.  Raises WalletNotFoundError if not found.
    Can be used as a pre-flight check before processing expensive requests.
    """
    if not wallet_id or not wallet_id.strip():
        raise WalletNotFoundError("wallet_id must not be empty.")

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = client.get(
                f"{MAINLAYER_BASE_URL}/v1/wallets/{wallet_id}",
                headers=_build_headers(),
            )
    except httpx.TimeoutException as exc:
        raise MainlayerError("Mainlayer API timed out while verifying wallet.") from exc
    except httpx.RequestError as exc:
        raise MainlayerError(f"Network error contacting Mainlayer: {exc}") from exc

    _raise_for_mainlayer_error(response)
    return True


# ---------------------------------------------------------------------------
# Pricing constants (single source of truth — also referenced by main.py)
# ---------------------------------------------------------------------------

PRICE_PER_CHAR_TRANSLATE = 0.00001       # $0.00001 per character
PRICE_PER_CHAR_BATCH     = 0.000008      # $0.000008 per character (batch discount)
PRICE_PER_DETECT_CALL    = 0.0001        # $0.0001 per detection call


def calculate_translation_cost(character_count: int) -> float:
    """Return the cost in USD for a single translate call."""
    return round(character_count * PRICE_PER_CHAR_TRANSLATE, 10)


def calculate_batch_cost(total_characters: int) -> float:
    """Return the cost in USD for a batch translate call."""
    return round(total_characters * PRICE_PER_CHAR_BATCH, 10)


def calculate_detect_cost() -> float:
    """Return the fixed cost in USD for a detect call."""
    return PRICE_PER_DETECT_CALL
