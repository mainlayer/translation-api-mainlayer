"""Translation API — pay-per-character via Mainlayer.

Endpoints
---------
POST /translate          — translate a single text ($0.00001/char)
POST /translate/batch    — translate up to 100 texts ($0.000008/char)
POST /detect             — detect language ($0.0001/call)
GET  /languages          — list supported languages (free)
GET  /pricing            — current price table (free)
GET  /health             — health probe (free)
"""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .billing import bill_translation, bill_batch_translation, bill_detect
from .models import (
    BatchTranslateRequest,
    BatchTranslateResponse,
    BatchTranslateResultItem,
    DetectRequest,
    DetectResponse,
    DetectionCandidate,
    ErrorResponse,
    LanguageEntry,
    LanguagesResponse,
    PricingResponse,
    PricingTier,
    TranslateRequest,
    TranslateResponse,
)
from .translator import UnsupportedLanguageError, detect_language, translate, translate_batch
from .languages import SUPPORTED_LANGUAGES, get_language_name
from .mainlayer import (
    PRICE_PER_CHAR_TRANSLATE,
    PRICE_PER_CHAR_BATCH,
    PRICE_PER_DETECT_CALL,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger("translation-api")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Translation API",
    description=(
        "Pay-per-character translation API with automatic language detection. "
        "Billing powered by Mainlayer."
    ),
    version="1.0.0",
    contact={"name": "Mainlayer", "url": "https://mainlayer.xyz"},
    license_info={"name": "MIT"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routes — free
# ---------------------------------------------------------------------------


@app.get(
    "/languages",
    response_model=LanguagesResponse,
    tags=["Info"],
    summary="List all supported language codes",
)
async def list_languages() -> LanguagesResponse:
    """Return all languages supported for translation and detection."""
    entries = [
        LanguageEntry(code=code, name=info["name"], native_name=info["native"])
        for code, info in SUPPORTED_LANGUAGES.items()
    ]
    return LanguagesResponse(languages=entries, count=len(entries))


@app.get(
    "/pricing",
    response_model=PricingResponse,
    tags=["Info"],
    summary="Current pricing (free)",
)
async def get_pricing() -> PricingResponse:
    """Return the current per-character pricing schedule."""
    return PricingResponse(
        tiers=[
            PricingTier(
                endpoint="/translate",
                unit="per character",
                price_usd=PRICE_PER_CHAR_TRANSLATE,
                description="Single-text translation.",
            ),
            PricingTier(
                endpoint="/translate/batch",
                unit="per character",
                price_usd=PRICE_PER_CHAR_BATCH,
                description="Batch translation (up to 100 texts, discounted rate).",
            ),
            PricingTier(
                endpoint="/detect",
                unit="per call",
                price_usd=PRICE_PER_DETECT_CALL,
                description="Language detection (flat rate per call).",
            ),
        ],
        notes=[
            "Minimum charge per call: $0.000001",
            "Billing is handled by Mainlayer. Supply X-Payer-Wallet header.",
        ],
    )


@app.get("/health", tags=["Info"], include_in_schema=False)
async def health() -> dict:
    return {"status": "ok", "service": "translation-api"}


# ---------------------------------------------------------------------------
# Routes — paid
# ---------------------------------------------------------------------------


@app.post(
    "/translate",
    response_model=TranslateResponse,
    tags=["Translation"],
    summary="Translate text ($0.00001/character)",
    responses={402: {"model": ErrorResponse, "description": "Payment required"}},
)
async def translate_text(
    body: TranslateRequest,
    x_payer_wallet: str = Header(default="", alias="X-Payer-Wallet"),
) -> TranslateResponse:
    """Translate `text` from `source_lang` to `target_lang`.

    Charged at **$0.00001 per character**. Supply your Mainlayer wallet in
    the `X-Payer-Wallet` header.
    """
    if not x_payer_wallet:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={"error": "payment_required", "info": "mainlayer.fr"},
        )

    try:
        translated = translate(
            text=body.text,
            source_lang=body.source_lang,
            target_lang=body.target_lang,
        )
    except UnsupportedLanguageError as exc:
        raise HTTPException(status_code=400, detail={"error": "unsupported_language", "message": str(exc)})

    char_count = len(body.text)
    cost = await bill_translation(wallet=x_payer_wallet, char_count=char_count)

    logger.info(
        "translate: wallet=%s chars=%d cost=$%.8f src=%s tgt=%s",
        x_payer_wallet,
        char_count,
        cost,
        body.source_lang,
        body.target_lang,
    )

    return TranslateResponse(
        translated_text=translated,
        source_lang=body.source_lang,
        target_lang=body.target_lang,
        character_count=char_count,
        cost_usd=cost,
    )


@app.post(
    "/translate/batch",
    response_model=BatchTranslateResponse,
    tags=["Translation"],
    summary="Batch translate (up to 100 texts, $0.000008/char)",
    responses={402: {"model": ErrorResponse, "description": "Payment required"}},
)
async def translate_batch_endpoint(
    body: BatchTranslateRequest,
    x_payer_wallet: str = Header(default="", alias="X-Payer-Wallet"),
) -> BatchTranslateResponse:
    """Translate up to 100 texts in a single call.

    Charged at the discounted batch rate of **$0.000008 per character**.
    """
    if not x_payer_wallet:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={"error": "payment_required", "info": "mainlayer.fr"},
        )

    items_dicts = [
        {
            "text": item.text,
            "source_lang": item.source_lang,
            "target_lang": item.target_lang,
        }
        for item in body.items
    ]

    results_raw = translate_batch(items_dicts)
    total_chars = sum(len(item.text) for item in body.items)
    cost = await bill_batch_translation(wallet=x_payer_wallet, total_chars=total_chars)

    results = [
        BatchTranslateResultItem(
            id=body.items[i].id,
            translated_text=r["translated_text"],
            source_lang=body.items[i].source_lang,
            target_lang=body.items[i].target_lang,
            character_count=len(body.items[i].text),
        )
        for i, r in enumerate(results_raw)
    ]

    logger.info(
        "batch translate: wallet=%s items=%d total_chars=%d cost=$%.8f",
        x_payer_wallet,
        len(body.items),
        total_chars,
        cost,
    )

    return BatchTranslateResponse(
        results=results,
        total_characters=total_chars,
        cost_usd=cost,
    )


@app.post(
    "/detect",
    response_model=DetectResponse,
    tags=["Detection"],
    summary="Detect language ($0.0001/call)",
    responses={402: {"model": ErrorResponse, "description": "Payment required"}},
)
async def detect_language_endpoint(
    body: DetectRequest,
    x_payer_wallet: str = Header(default="", alias="X-Payer-Wallet"),
) -> DetectResponse:
    """Detect the language of the supplied text.

    Charged at a flat rate of **$0.0001 per call**.
    """
    if not x_payer_wallet:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={"error": "payment_required", "info": "mainlayer.fr"},
        )

    detection = detect_language(body.text)
    cost = await bill_detect(wallet=x_payer_wallet)

    detected_code = detection["detected"]
    language_name = get_language_name(detected_code) or detected_code

    alternatives = [
        DetectionCandidate(
            language_code=c["code"],
            language_name=get_language_name(c["code"]) or c["code"],
            confidence=c["confidence"],
        )
        for c in detection.get("candidates", [])
    ]

    return DetectResponse(
        detected_language=detected_code,
        language_name=language_name,
        confidence=detection["confidence"],
        alternatives=alternatives,
        cost_usd=cost,
    )


# ---------------------------------------------------------------------------
# Exception handler
# ---------------------------------------------------------------------------


@app.exception_handler(Exception)
async def generic_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "message": str(exc)},
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "false").lower() == "true",
    )
