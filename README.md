# Translation API — Mainlayer

Pay-per-character translation API with automatic language detection. 100+ languages. Billing via [Mainlayer](https://mainlayer.fr).

## Pricing

| Endpoint | Rate |
|----------|------|
| `/translate` | $0.00001/character |
| `/translate/batch` | $0.000008/character (discounted) |
| `/detect` | $0.0001/call (flat) |

## Quick start

```bash
pip install -e ".[dev]"
MAINLAYER_API_KEY=sk_... uvicorn src.main:app --reload
```

## Example — single translation

```bash
curl -X POST http://localhost:8000/translate \
  -H "X-Payer-Wallet: wallet_abc123" \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello world", "source_lang": "en", "target_lang": "fr"}'
```

## Example — batch translation

```bash
curl -X POST http://localhost:8000/translate/batch \
  -H "X-Payer-Wallet: wallet_abc123" \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {"id": "1", "text": "Hello", "source_lang": "en", "target_lang": "de"},
      {"id": "2", "text": "Goodbye", "source_lang": "en", "target_lang": "ja"}
    ]
  }'
```

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/languages` | List 100+ supported languages |
| `GET` | `/pricing` | Current pricing |
| `POST` | `/translate` | Translate a single text |
| `POST` | `/translate/batch` | Translate up to 100 texts |
| `POST` | `/detect` | Detect language |

## Running tests

```bash
pytest tests/ -v
```
