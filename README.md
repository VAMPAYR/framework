# E-S Framework AI System

A general-purpose AI system implementing the Essentialist-Stability (E-S) Projection Audit framework for rigorous knowledge verification across any domain.

## The Core Idea

The E-S framework addresses AI hallucinations by restructuring projections as **conditional deductions** with explicit, auditable premises:

1. **Instantiation**: Does the entity actually possess the claimed essence?
2. **Stability**: Will the essence persist over the projection horizon?
3. **Conditions & Laws**: Are the relevant conditions met and laws valid?

If all premises are verified, the conclusion follows necessarily (Theorem 4.1). If any premise fails, the system returns a specific diagnostic failure code.

## Setup

```bash
# Activate virtual environment
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Copy environment template
copy .env.template .env
# Edit .env with your API keys
```

## Configuration

Set the following in `.env`:
- `GEMINI_API_KEY`: Your Google Gemini API key
- `SEMANTIC_SCHOLAR_API_KEY`: (Optional) For academic literature access

## Usage

```bash
# Start the web UI
python -m src.ui.app

# Run from command line
python -m src.cli query "Will this transistor function correctly for 10 years?"
```

## Project Structure

```
src/
├── core/           # E-S framework logic (Algorithm 1)
├── ai/             # Gemini integration, feedback loops
├── documents/      # PDF processing, RAG
├── knowledge/      # Laws database, interference catalog
└── ui/             # Web interface
```

## The Algorithm

The system implements Algorithm 1 from the E-S framework paper:

| Phase | Name | Failure Code |
|-------|------|--------------|
| 1 | Instantiation Verification | `INSTANTIATION_FAILURE` |
| 2 | Stability Audit | `STABILITY_UNWARRANTED` |
| 3 | Conditions Verification | `CONDITIONS_FAILURE` |
| 4 | Laws Verification | `LAWS_UNSTABLE` |
| 5 | Deduction | Returns B(x, t⊕Δt) |

## License

MIT
