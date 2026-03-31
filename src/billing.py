"""Per-character Mainlayer billing for the Translation API."""

from __future__ import annotations

import logging
import os

from fastapi import HTTPException, status

from .mainlayer import (
    MAINLAYER_API_KEY,
    calculate_batch_cost,
    calculate_detect_cost,
    calculate_translation_cost,
    charge,
    MainlayerError,
    InsufficientFundsError,
    WalletNotFoundError,
)

logger = logging.getLogger(__name__)


def _dev_mode() -> bool:
    return os.getenv("MAINLAYER_DEV_MODE", "false").lower() == "true"


async def bill_translation(wallet: str, char_count: int) -> float:
    """Charge wallet for a single translation and return the cost in USD."""
    cost = calculate_translation_cost(char_count)
    if not MAINLAYER_API_KEY or _dev_mode():
        logger.debug("Dev mode: skip charge $%.8f for translate wallet=%s", cost, wallet)
        return cost
    _do_charge(wallet=wallet, amount_usd=cost, description=f"Translate {char_count} chars")
    return cost


async def bill_batch_translation(wallet: str, total_chars: int) -> float:
    """Charge wallet for a batch translation and return the cost in USD."""
    cost = calculate_batch_cost(total_chars)
    if not MAINLAYER_API_KEY or _dev_mode():
        logger.debug("Dev mode: skip charge $%.8f for batch translate wallet=%s", cost, wallet)
        return cost
    _do_charge(wallet=wallet, amount_usd=cost, description=f"Batch translate {total_chars} chars")
    return cost


async def bill_detect(wallet: str) -> float:
    """Charge wallet for a language detection call and return the cost in USD."""
    cost = calculate_detect_cost()
    if not MAINLAYER_API_KEY or _dev_mode():
        logger.debug("Dev mode: skip charge $%.8f for detect wallet=%s", cost, wallet)
        return cost
    _do_charge(wallet=wallet, amount_usd=cost, description="Language detection")
    return cost


def _do_charge(wallet: str, amount_usd: float, description: str) -> None:
    """Call Mainlayer charge() and map errors to HTTP exceptions."""
    try:
        charge(wallet_id=wallet, amount_usd=amount_usd, description=description)
    except InsufficientFundsError as exc:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={"error": "insufficient_funds", "message": str(exc), "info": "mainlayer.fr"},
        ) from exc
    except WalletNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "wallet_not_found", "message": str(exc)},
        ) from exc
    except MainlayerError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"error": "billing_error", "message": str(exc)},
        ) from exc
