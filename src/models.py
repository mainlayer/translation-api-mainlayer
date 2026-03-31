"""
Pydantic models for request/response validation.
"""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=50_000, description="Text to translate")
    source_lang: str = Field(..., min_length=2, max_length=10, description="BCP-47 source language code")
    target_lang: str = Field(..., min_length=2, max_length=10, description="BCP-47 target language code")

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text must not be blank")
        return v


class BatchTranslateItem(BaseModel):
    id: str | None = Field(None, description="Optional client-supplied identifier for this item")
    text: str = Field(..., min_length=1, max_length=50_000, description="Text to translate")
    source_lang: str = Field(..., min_length=2, max_length=10)
    target_lang: str = Field(..., min_length=2, max_length=10)

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text must not be blank")
        return v


class BatchTranslateRequest(BaseModel):
    items: list[BatchTranslateItem] = Field(
        ..., min_length=1, max_length=100, description="List of translation requests (max 100)"
    )


class DetectRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=10_000, description="Text for language detection")

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text must not be blank")
        return v


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------

class TranslateResponse(BaseModel):
    translated_text: str = Field(..., description="The translated output")
    source_lang: str = Field(..., description="Source language code used")
    target_lang: str = Field(..., description="Target language code")
    character_count: int = Field(..., description="Number of characters billed")
    cost_usd: float = Field(..., description="Cost of this request in USD")


class BatchTranslateResultItem(BaseModel):
    id: str | None = Field(None, description="Client-supplied identifier, if provided")
    translated_text: str
    source_lang: str
    target_lang: str
    character_count: int


class BatchTranslateResponse(BaseModel):
    results: list[BatchTranslateResultItem]
    total_characters: int = Field(..., description="Total characters billed across all items")
    cost_usd: float = Field(..., description="Total cost in USD")


class DetectionCandidate(BaseModel):
    language_code: str
    language_name: str
    confidence: float = Field(..., ge=0.0, le=1.0)


class DetectResponse(BaseModel):
    detected_language: str = Field(..., description="Most likely language code")
    language_name: str = Field(..., description="Human-readable language name")
    confidence: float = Field(..., ge=0.0, le=1.0)
    alternatives: list[DetectionCandidate] = Field(
        default_factory=list, description="Other candidate languages with confidence scores"
    )
    cost_usd: float = Field(..., description="Cost of this detection call in USD")


class LanguageEntry(BaseModel):
    code: str
    name: str
    native_name: str


class LanguagesResponse(BaseModel):
    languages: list[LanguageEntry]
    count: int


class PricingTier(BaseModel):
    endpoint: str
    unit: str
    price_usd: float
    description: str


class PricingResponse(BaseModel):
    currency: str = "USD"
    tiers: list[PricingTier]
    notes: list[str]


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
