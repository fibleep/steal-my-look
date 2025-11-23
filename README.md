# Steal My Look

An AI-powered app that analyzes photos to identify clothing items and finds similar products to purchase. Built with Stripe's Agentic Commerce Protocol (ACP) for AI agent-driven checkouts.

## Features

- **Image Segmentation**: Uses Gemini 2.5 to detect and segment clothing items from photos
- **Visual Similarity Search**: Uses DINOv2 embeddings + FAISS to find similar products
- **ACP Integration**: Implements Stripe's Agentic Commerce Protocol for AI agent checkouts
- **Shopping Cart**: Simple cart with checkout functionality

## Architecture

```
Image Upload → Gemini 2.5 (segment clothing) → DINOv2 (embeddings)
                                                      ↓
                                              FAISS (similarity search)
                                                      ↓
                                              Product Matches
                                                      ↓
                                              ACP Checkout → Stripe Payment
```

## Tech Stack

- **Backend**: Python + FastAPI
- **Image Segmentation**: Google Gemini 2.5
- **Embeddings**: DINOv2 (facebook/dinov2-base)
- **Vector Search**: FAISS
- **Database**: SQLite
- **Payments**: Stripe (with ACP support)

## Setup

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) - Fast Python package manager

Install uv:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Quick Start

```bash
# 1. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 2. Initialize (install deps + seed database)
make init

# 3. Run the server
make dev
```

Visit http://localhost:8000 to use the app.

### Environment Variables

Required keys in `.env`:
- `GEMINI_API_KEY` - Get from [Google AI Studio](https://aistudio.google.com/app/apikey)
- `STRIPE_SECRET_KEY` - Get from [Stripe Dashboard](https://dashboard.stripe.com/test/apikeys)

### Available Commands

```bash
make help          # Show all commands
make init          # Install deps + seed database
make install       # Install dependencies only
make seed          # Seed database with sample products
make dev           # Run with auto-reload
make run           # Run production server
make clean         # Remove generated files
make rebuild-index # Rebuild FAISS search index
```

## API Endpoints

### Main Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Web interface |
| `/analyze` | POST | Upload image for analysis |
| `/products` | GET | List all products |
| `/products/{id}` | GET | Get single product |
| `/categories` | GET | List categories |
| `/health` | GET | Health check |

### ACP Endpoints (Agentic Commerce Protocol)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/acp/checkout` | POST | Create checkout session |
| `/acp/checkout/{id}` | GET | Get checkout state |
| `/acp/checkout/{id}` | PUT | Update checkout |
| `/acp/checkout/{id}/complete` | POST | Complete with SPT |
| `/acp/checkout/{id}/cancel` | POST | Cancel checkout |

## ACP Integration

This app implements the [Agentic Commerce Protocol](https://www.agenticcommerce.dev/) which allows AI agents to:

1. Create checkouts from SKUs
2. Update buyer/shipping information
3. Complete payment using SharedPaymentTokens (SPT)

Example agent flow:
```python
# 1. Agent creates checkout
POST /acp/checkout
{"items": [{"sku": "SHIRT-001", "quantity": 1}]}

# 2. Agent updates buyer info
PUT /acp/checkout/{id}
{"buyer_info": {"email": "user@example.com"}, "shipping_address": {...}}

# 3. Agent completes with SPT
POST /acp/checkout/{id}/complete
{"shared_payment_token": "spt_xxxxx"}
```

## Project Structure

```
steal-my-look/
├── app/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Settings
│   ├── models.py            # Pydantic models
│   ├── services/
│   │   ├── gemini.py        # Image segmentation
│   │   ├── embeddings.py    # DINOv2 embeddings
│   │   └── similarity.py    # FAISS search
│   ├── acp/
│   │   ├── routes.py        # ACP endpoints
│   │   ├── schemas.py       # ACP models
│   │   └── stripe_client.py # Stripe integration
│   └── db/
│       ├── database.py      # SQLite setup
│       └── seed.py          # Sample data
├── static/
│   └── index.html           # Frontend
├── data/                    # DB & FAISS index
├── requirements.txt
└── .env
```

## Development

### Rebuild FAISS Index

If you modify products, rebuild the index:

```bash
curl -X POST http://localhost:8000/admin/rebuild-index
```

### Testing ACP Endpoints

```bash
# Create checkout
curl -X POST http://localhost:8000/acp/checkout \
  -H "Content-Type: application/json" \
  -d '{"items": [{"sku": "SHIRT-001", "quantity": 1}]}'

# Get checkout state
curl http://localhost:8000/acp/checkout/{checkout_id}
```

## License

MIT
