# E-S Framework AI System

A general-purpose AI system implementing the Essentialist-Stability (E-S) Projection Audit framework for rigorous knowledge verification and paper analysis.

## Features

### Analysis Modes
- **Verify Claim** - Check if a statement is supported by evidence
- **Analyze Premises** - Identify explicit, hidden, and questionable assumptions
- **Find Gaps** - Discover research gaps and limitations
- **Explain** - Get step-by-step reasoning
- **Full Paper Analysis** - Comprehensive analysis of premises, claims, gaps, and methodology

### Security
- Rate limiting (30 requests/min for chat, 10/hr for uploads)
- Security headers (CSP, X-Frame-Options, HSTS)
- Input validation (100KB max)
- CORS restrictions in production

## Setup

```bash
# Activate virtual environment
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.template .env
# Edit .env with your GEMINI_API_KEY
```

## Usage

```bash
# Start the web UI
flask --app src.ui.app run --port 5000

# Or with debug mode
flask --app src.ui.app run --debug --port 5000
```

Then open http://localhost:5000

### Analyzing a Paper
1. Select "Full Paper Analysis" from the mode dropdown
2. Paste your paper or abstract
3. Click Analyze

The system will return:
- Overall assessment
- Key strengths and concerns
- Claims with evidence quality ratings
- Premises (explicit, hidden, theoretical)
- Research gaps with severity
- Methodology assessment
- Recommendations

## Project Structure

```
src/
├── core/           # E-S framework logic
│   ├── audit_engine.py    # Main 5-phase audit
│   ├── paper_analyzer.py  # Full paper analysis
│   ├── claim_analyzer.py  # Claim verification
│   ├── gap_analysis.py    # Gap detection
│   └── models.py          # Data models
├── ai/             # Gemini integration
│   ├── gemini_client.py   # Google Search grounding
│   └── academic_client.py # Academic search
├── documents/      # PDF processing, RAG
│   ├── pdf_processor.py
│   └── rag_system.py
├── knowledge/      # Laws database
│   └── database.py
└── ui/             # Web interface
    ├── app.py      # Flask API with security
    ├── templates/  # HTML
    └── static/     # CSS, JS
```

## Configuration

Set in `.env`:
```
GEMINI_API_KEY=your-key-here
SECRET_KEY=generate-secure-random-string
FLASK_ENV=production
FLASK_DEBUG=false
```

## Security

See [SECURITY.md](SECURITY.md) for:
- Production deployment checklist
- Security features documentation
- Vulnerability reporting

## Testing

```bash
python -m pytest tests/ -v
```

## License

MIT
