# CVR AI — Intelligent Cost Value Reconciliation

**AI-powered monthly CVR reporting for construction projects.**

Built by **Saif Ali Khan** — Quantity Surveyor (5 yrs) · MSc Data Science

---

## What It Does

CVR AI transforms the monthly Cost Value Reconciliation from a weekend spreadsheet exercise into an automated, AI-narrated process. Upload your cost and value data, and get:

- **Interactive CVR Dashboard** — Summary cards, RAG indicators, Plotly charts
- **AI Narrative Reports** — GPT-4 generated executive summaries and package commentary
- **Movement Analysis** — Compare this month vs last month, flag significant movers
- **One-Page PDF Summary** — The report your Commercial Director actually reads
- **Excel Export** — Full workbook with Summary, Movement, and Risk Register tabs
- **REST API** — Integrate CVR analysis into your own systems

### Tier 1 Enhancements

1. **Multi-Project Portfolio Dashboard** — Aggregate metrics across projects, ranked by margin
2. **Trend Analysis** — Track margins over 6+ months, early warning flags for deterioration
3. **AI CD Questions Predictor** — Top 5 questions your Commercial Director will ask, with suggested answers
4. **Industry Benchmarking** — Compare per-package margins against sector benchmarks
5. **Cash Flow Forecast** — S-curve projection with peak demand identification

---

## Quick Start

```bash
# Clone
git clone https://github.com/yourusername/cvr-ai.git
cd cvr-ai

# Install
pip install -r requirements.txt

# Run
streamlit run app.py
```

Open `http://localhost:8501` and click **Load Sample Project** to see a realistic €15M Dublin commercial office project.

### With Docker

```bash
docker build -t cvr-ai .
docker run -p 8501:8501 cvr-ai
```

### API Server

```bash
uvicorn api:app --host 0.0.0.0 --port 8000
```

API docs at `http://localhost:8000/docs`

---

## Project Structure

```
cvr-generator/
├── app.py                    # Streamlit dashboard
├── api.py                    # FastAPI entry point
├── core/
│   ├── cvr_engine.py         # Core CVR calculations
│   ├── data_parser.py        # File parsing + validation
│   ├── movement_analyser.py  # Month-on-month comparison
│   ├── risk_scorer.py        # Risk identification
│   ├── narrative_generator.py# AI + template narratives
│   └── exporter.py           # Excel + PDF exports
├── api/
│   ├── models.py             # Pydantic schemas
│   ├── auth.py               # API key management
│   └── routes.py             # API endpoints
├── prompts/
│   └── prompts.py            # AI prompt templates
├── sample_data/              # €15M Dublin office project
├── templates/
│   ├── sample_data.json      # Project metadata
│   └── cvr_template.xlsx     # Downloadable input template
├── static/
│   └── style.css             # Custom styling
├── requirements.txt
├── Dockerfile
├── .env.example
└── README.md
```

---

## Sample Data

The included sample data represents a **€15M commercial office development in Dublin**:

| Package | Status | Scenario |
|---------|--------|----------|
| Mechanical (HVAC) | 🔴 RED | Cost overrun, margin at 0.9% |
| Electrical | 🟡 AMBER | Margin at 3.2%, trend stabilising |
| External Works | 🟡 AMBER | €85K pending variation |
| Prelims | 🟡 AMBER | Running over budget |
| All others | 🟢 GREEN | Healthy margins 5–12% |

Overall project margin: **4.2%** (AMBER)

---

## AI Integration

CVR AI works with or without an OpenAI API key:

- **With key**: GPT-4 generates context-aware narratives, CD questions, and commentary
- **Without key**: Template-based fallbacks produce professional reports using rule-driven logic

Set your key in `.env`:
```
OPENAI_API_KEY=sk-your-key-here
```

---

## API Reference

### Authentication

All requests require an `X-API-Key` header.

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/cvr/generate` | Generate full CVR analysis |
| POST | `/api/v1/cvr/narrative` | Generate AI narrative |
| POST | `/api/v1/cvr/export/excel` | Download Excel workbook |
| POST | `/api/v1/cvr/export/pdf` | Download PDF summary |
| GET | `/api/v1/cvr/template` | Get input template |
| POST | `/api/v1/auth/key` | Create API key |
| GET | `/api/v1/auth/usage` | Check usage |

### Tiers

| Tier | Requests/Month | Price |
|------|---------------|-------|
| Free | 50 | $0 |
| Basic | 500 | $29 |
| Pro | 2,000 | $79 |

---

## Tech Stack

- **Frontend**: Streamlit, Plotly
- **Backend**: FastAPI, Pydantic
- **AI**: OpenAI GPT-4 (with template fallbacks)
- **Data**: Pandas, NumPy
- **Export**: openpyxl (Excel), fpdf2 (PDF)
- **Auth**: SQLite, SHA-256 hashed API keys
- **Deploy**: Docker

---

## Why This Exists

Every QS spends their weekend building CVRs in Excel. The process is manual, error-prone, and repetitive. CVR AI automates the calculations, generates the narrative your CD expects, and produces the one-page summary that actually gets read.

This is a portfolio project that demonstrates applied data science in construction — not a toy demo, but a tool built by a QS who has sat through hundreds of CVR reviews.

---

## License

MIT

## Author

**Saif Ali Khan**
Quantity Surveyor · MSc Data Science
