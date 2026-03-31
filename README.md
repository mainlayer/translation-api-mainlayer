# Translation API

Pay-per-character translation API with automatic language detection. 100+ languages. Billing via [Mainlayer](https://mainlayer.fr).

This is a production-ready translation API that automatically bills per character. Deploy instantly and start accepting payments for translations.

## Features

- **100+ language support** — any language to any language
- **Per-character billing** — $0.00001/character (standard), $0.000008/character (batch)
- **Language detection** — automatic language identification with confidence scores
- **Batch translation** — translate up to 100 texts in one call (20% discount)
- **Mainlayer integration** — automatic payment verification and billing
- **Full Mainlayer API compatibility** — mock implementations for testing

## 5-Minute Quickstart

### 1. Prerequisites

```bash
git clone <this-repo>
cd translation-api-mainlayer
python -m venv venv
source venv/bin/activate  # or: .\venv\Scripts\activate on Windows
```

### 2. Install and configure

```bash
pip install -r requirements.txt
cp .env.example .env

# Edit .env with your Mainlayer credentials:
# MAINLAYER_API_KEY=sk_live_...
# MAINLAYER_ENABLED=false  # for local testing
```

### 3. Run the server

```bash
# Development with auto-reload
uvicorn src.main:app --reload

# Open http://localhost:8000/docs for interactive API docs
```

### 4. Translate text

```python
import httpx

client = httpx.Client()

# Single translation
response = client.post(
    "http://localhost:8000/translate",
    json={
        "text": "Hello, world!",
        "source_lang": "en",
        "target_lang": "fr",
    },
    headers={"X-Payer-Wallet": "user_123"}
)

print(response.json())
# {
#   "translated_text": "Bonjour le monde!",
#   "source_lang": "en",
#   "target_lang": "fr",
#   "character_count": 13,
#   "cost_usd": 0.00013
# }
```

## API Endpoints

### `POST /translate`

Translate a single text from one language to another.

**Request:**
```json
{
  "text": "Hello, world!",
  "source_lang": "en",
  "target_lang": "fr"
}
```

**Headers:**
- `X-Payer-Wallet` (required) — Your Mainlayer wallet address

**Response (200 OK):**
```json
{
  "translated_text": "Bonjour le monde!",
  "source_lang": "en",
  "target_lang": "fr",
  "character_count": 13,
  "cost_usd": 0.00013
}
```

**Error (402 Payment Required):**
```json
{
  "error": "payment_required",
  "info": "mainlayer.fr"
}
```

### `POST /translate/batch`

Translate up to 100 texts in a single call at a discounted rate.

**Request:**
```json
{
  "items": [
    {
      "id": "1",
      "text": "Hello",
      "source_lang": "en",
      "target_lang": "de"
    },
    {
      "id": "2",
      "text": "Goodbye",
      "source_lang": "en",
      "target_lang": "ja"
    }
  ]
}
```

**Response (200 OK):**
```json
{
  "results": [
    {
      "id": "1",
      "translated_text": "Hallo",
      "source_lang": "en",
      "target_lang": "de",
      "character_count": 5
    },
    {
      "id": "2",
      "translated_text": "さようなら",
      "source_lang": "en",
      "target_lang": "ja",
      "character_count": 7
    }
  ],
  "total_characters": 12,
  "cost_usd": 0.000096
}
```

### `POST /detect`

Detect the language of supplied text with confidence scores.

**Request:**
```json
{
  "text": "Bonjour, comment allez-vous?"
}
```

**Response (200 OK):**
```json
{
  "detected_language": "fr",
  "language_name": "French",
  "confidence": 0.98,
  "alternatives": [
    {
      "language_code": "es",
      "language_name": "Spanish",
      "confidence": 0.01
    }
  ],
  "cost_usd": 0.0001
}
```

### `GET /languages`

List all 100+ supported languages.

**Response (200 OK):**
```json
{
  "languages": [
    {
      "code": "en",
      "name": "English",
      "native_name": "English"
    },
    {
      "code": "fr",
      "name": "French",
      "native_name": "Français"
    }
  ],
  "count": 100
}
```

### `GET /pricing`

Get current pricing tiers.

## Pricing

| Endpoint | Rate | Best For |
|----------|------|----------|
| `/translate` | $0.00001/character | Individual translations |
| `/translate/batch` | $0.000008/character | Bulk translation (20% discount) |
| `/detect` | $0.0001/call | Language detection |

**Example costs:**
- "Hello world" (11 chars) → $0.00011
- 100 texts, 1,000 chars total (batch) → $0.008
- Language detection → $0.0001 per call

## Supported Languages

100+ languages including:
- **Major**: English, French, German, Spanish, Italian, Portuguese, Dutch, Russian
- **Asian**: Chinese (Simplified/Traditional), Japanese, Korean, Hindi, Thai, Vietnamese
- **Others**: Arabic, Polish, Turkish, Swedish, Norwegian, Danish, Finnish, Greek, and many more

Get the full list: `GET /languages`

## Local Development (no payment)

For testing without Mainlayer integration:

```bash
MAINLAYER_ENABLED=false uvicorn src.main:app --reload

# Now requests work without payment tokens
curl -X POST http://localhost:8000/translate \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hello",
    "source_lang": "en",
    "target_lang": "fr"
  }'
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `MAINLAYER_API_KEY` | Yes* | — | Your Mainlayer API key |
| `MAINLAYER_ENABLED` | No | `true` | Set to `false` for local development |
| `MAINLAYER_BASE_URL` | No | `https://api.mainlayer.fr` | Override Mainlayer endpoint |
| `LOG_LEVEL` | No | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `CORS_ORIGINS` | No | `*` | Allowed CORS origins (comma-separated) |
| `HOST` | No | `0.0.0.0` | Server bind address |
| `PORT` | No | `8000` | Server port |

*Required only if `MAINLAYER_ENABLED=true`

## Running Tests

```bash
pytest tests/ -v

# With coverage
pytest tests/ --cov=src/
```

## Deployment

### Docker

```bash
docker build -t translation-api .
docker run -e MAINLAYER_API_KEY=sk_... -p 8000:8000 translation-api
```

### Railway

```bash
railway up
```

### Fly.io

```bash
fly launch
fly deploy
```

## Support

- Docs: [docs.mainlayer.fr](https://docs.mainlayer.fr)
- Issues: GitHub issues on this repository
- Community: [mainlayer.fr/discord](https://mainlayer.fr/discord)
