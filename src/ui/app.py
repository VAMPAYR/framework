"""
E-S Framework: Flask Web Application

Chat-style interface for the E-S Projection Audit system.

Based on the E-S framework by Albaraa Mesawi.
"""

import logging
import asyncio
from pathlib import Path
import os

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.utils import secure_filename

# Import our modules
from ..config import get_settings
from ..core.models import AuditRequest, AuditResult
from ..core.audit_engine import ESProjectionAudit
from ..core.gap_analysis import GapAnalyzer
from ..core.claim_analyzer import ClaimAnalyzer
from ..core.paper_analyzer import PaperAnalyzer
from ..core.paper_workflow import PaperWorkflowOrchestrator, WorkflowMode
from ..ai.gemini_client import GeminiClient
from ..ai.academic_client import AcademicSearcher
from ..documents.pdf_processor import PDFProcessor
from ..documents.rag_system import RAGSystem
from ..knowledge.database import Database

logger = logging.getLogger(__name__)

# ========================================
# Security Configuration
# ========================================

# Maximum input sizes
MAX_MESSAGE_LENGTH = 100000  # 100KB for paper text
MAX_QUERY_LENGTH = 5000     # 5KB for simple queries

# Allowed CORS origins (restrict in production)
ALLOWED_ORIGINS = [
    "http://localhost:5000",
    "http://127.0.0.1:5000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

# Initialize Flask app
app = Flask(__name__)
settings = get_settings()

# Security: Validate production configuration
if settings.flask_env == "production":
    if settings.secret_key == "change-this-in-production":
        logger.critical("SECURITY: SECRET_KEY must be changed for production!")
    if settings.flask_debug:
        logger.warning("SECURITY: FLASK_DEBUG should be False in production")

app.secret_key = settings.secret_key
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# CORS: Restrict to allowed origins
CORS(app, origins=ALLOWED_ORIGINS if settings.flask_env == "production" else "*")

# Rate Limiting
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per hour", "50 per minute"],
    storage_uri="memory://",
)

# Initialize components
db = Database()
gemini = GeminiClient()
academic_searcher = AcademicSearcher(ai_client=gemini)  # Pass AI for relevance filtering
pdf_processor = PDFProcessor()
# Lazy-load RAG system to reduce cold start time and memory pressure
_rag_system = None

def get_rag_system():
    """Lazy-load RAG system on first use."""
    global _rag_system
    if _rag_system is None:
        _rag_system = RAGSystem()
    return _rag_system

gap_analyzer = GapAnalyzer()
audit_engine = ESProjectionAudit(ai_client=gemini)
claim_analyzer = ClaimAnalyzer(ai_client=gemini)
paper_analyzer = PaperAnalyzer(ai_client=gemini)
paper_workflow = PaperWorkflowOrchestrator(ai_client=gemini, pdf_processor=pdf_processor)


# ========================================
# Security Middleware
# ========================================

@app.after_request
def add_security_headers(response):
    """Add security headers to all responses."""
    # Prevent MIME type sniffing
    response.headers['X-Content-Type-Options'] = 'nosniff'
    # Prevent clickjacking
    response.headers['X-Frame-Options'] = 'DENY'
    # XSS protection
    response.headers['X-XSS-Protection'] = '1; mode=block'
    # Content Security Policy
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'"
    )
    # HSTS in production only
    if settings.flask_env == "production" and not settings.flask_debug:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response


# ========================================
# Helper Functions
# ========================================

def run_async(coro):
    """Run an async coroutine synchronously."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


async def handle_premise_analysis(query: str, sources) -> dict:
    """Analyze hidden and explicit premises in a statement."""
    prompt = f"""Analyze the following statement and identify its premises:

STATEMENT: {query}

Identify:
1. EXPLICIT PREMISES - assumptions that are directly stated
2. HIDDEN PREMISES - assumptions that are implied but not stated
3. QUESTIONABLE PREMISES - assumptions that might not hold true

Return as JSON:
{{
    "explicit_premises": ["list of stated assumptions"],
    "hidden_premises": ["list of unstated but assumed things"],
    "questionable_premises": ["premises that should be examined"],
    "summary": "Brief summary of the premise analysis"
}}"""
    
    result = await gemini._generate_json(prompt)
    
    if not result:
        return {
            "type": "premise_analysis",
            "explicit_premises": [],
            "hidden_premises": ["Could not analyze - please try again"],
            "questionable_premises": []
        }
    
    return {
        "type": "premise_analysis",
        "explicit_premises": result.get("explicit_premises", []),
        "hidden_premises": result.get("hidden_premises", []),
        "questionable_premises": result.get("questionable_premises", [])
    }


async def handle_gap_analysis(query: str, sources) -> dict:
    """Find research gaps in a topic area."""
    source_context = "\n".join([
        f"- {s.title}" for s in sources[:5]
    ]) if sources else "No sources found"
    
    prompt = f"""Analyze research gaps for the following topic:

TOPIC: {query}

AVAILABLE LITERATURE:
{source_context}

Identify:
1. What is currently KNOWN about this topic
2. What are the GAPS in the research
3. What research questions would help fill these gaps
4. Suggested approaches for new research

Return as JSON:
{{
    "known_summary": "What we currently know",
    "gaps": [
        {{
            "area": "Name of the gap area",
            "description": "What is missing",
            "research_question": "A specific question to investigate"
        }}
    ],
    "suggested_approaches": ["Research methods that could help"]
}}"""
    
    result = await gemini._generate_json(prompt)
    
    if not result:
        return {
            "type": "gap_analysis",
            "known_summary": "Limited information available for analysis",
            "gaps": [{"area": "General", "description": "Unable to analyze gaps", "research_question": "What evidence exists?"}],
            "suggested_approaches": ["Literature review", "Expert consultation"]
        }
    
    return {
        "type": "gap_analysis",
        "known_summary": result.get("known_summary", ""),
        "gaps": result.get("gaps", []),
        "suggested_approaches": result.get("suggested_approaches", [])
    }


async def handle_explanation(query: str, sources) -> dict:
    """Provide step-by-step explanation of a topic or claim."""
    prompt = f"""Explain the following step-by-step:

TOPIC/CLAIM: {query}

Break this down into clear, logical steps that explain the reasoning or process.
For each step, provide a title and clear explanation.

Return as JSON:
{{
    "steps": [
        {{
            "title": "Step name",
            "content": "Detailed explanation"
        }}
    ],
    "conclusion": "Final summary"
}}"""
    
    result = await gemini._generate_json(prompt)
    
    if not result:
        return {
            "type": "explanation",
            "steps": [{"title": "Analysis", "content": "Unable to generate explanation. Please try again."}],
            "conclusion": "Please try rephrasing your question."
        }
    
    return {
        "type": "explanation",
        "steps": result.get("steps", []),
        "conclusion": result.get("conclusion", "")
    }


async def handle_direct_verification(query: str) -> dict:
    """
    Analyze a claim using the ClaimAnalyzer.
    
    Uses type-specific analysis with iterative self-critique.
    Searches academic literature, filters for relevance, and integrates into analysis.
    """
    # Search and filter for relevant academic sources (AI-powered filtering)
    sources = await academic_searcher.search_and_filter(query, limit_per_source=10)
    
    # Run analysis with filtered sources integrated into the prompt
    result = await claim_analyzer.analyze(query, sources=sources)
    
    # Format sources for frontend
    formatted_sources = []
    for source in sources[:5]:  # Top 5 relevant sources
        formatted_sources.append({
            "title": source.title,
            "authors": ", ".join(source.authors) if source.authors else None,
            "year": source.year,
            "url": source.url,
            "citation_count": source.citation_count
        })
    
    return {
        "type": "audit_result",
        "success": result.verdict == "verified",
        "confidence": result.confidence,
        "content": result.summary,
        "evidence": result.key_points,
        "sources": formatted_sources,
        "knowledge_gaps": [
            {"description": u, "research_question": "What evidence would clarify this?"}
            for u in result.uncertainties
        ],
        "thinking_process": result.thinking_process,
        "thinking_steps": result.thinking_steps,
        "claim_type": result.claim_type.value,
        # Enhanced response quality fields
        "specific_metrics": result.specific_metrics,
        "study_quality_note": result.study_quality_note,
        "phase_explanations": result.phase_explanations,
        # New root cause fix fields
        "causal_mechanism": result.causal_mechanism,
        "context_comparison": result.context_comparison,
        "why_evidence_mixed": result.why_evidence_mixed,
        "sources_used": result.sources_used,
        # Philosophical debate fields
        "positions": result.positions,
        "big_picture": result.big_picture,
        "why_unresolved": result.why_unresolved,
        "recent_developments": result.recent_developments,
        "key_terms": result.key_terms,
        "further_reading": result.further_reading
    }


async def handle_paper_analysis(paper_text: str) -> dict:
    """
    Comprehensive analysis of an academic paper.
    
    Analyzes premises, gaps, claims, and methodology.
    """
    result = await paper_analyzer.analyze_paper(paper_text)
    
    # Format premises for response
    premises_data = {
        "explicit": [{"content": p.content, "justified": p.is_justified, "concerns": p.concerns} 
                    for p in result.premises.explicit],
        "hidden": [{"content": p.content, "concerns": p.concerns} 
                  for p in result.premises.hidden],
        "theoretical": [{"content": p.content, "justified": p.is_justified, "concerns": p.concerns} 
                       for p in result.premises.theoretical],
        "empirical": [{"content": p.content, "justified": p.is_justified, "concerns": p.concerns} 
                     for p in result.premises.empirical],
        "methodological": [{"content": p.content, "justified": p.is_justified, "concerns": p.concerns} 
                          for p in result.premises.methodological],
        "conceptual": [{"content": p.content, "concerns": p.concerns} 
                      for p in result.premises.conceptual],
        "summary": result.premises.summary,
        "total": result.premises.total_premises,
        "questionable_count": len(result.premises.questionable_premises)
    }
    
    # Format gaps for response
    gaps_data = [
        {
            "area": g.area,
            "description": g.description,
            "severity": g.severity.value,
            "research_question": g.research_question,
            "how_to_address": g.how_to_address
        }
        for g in result.gaps
    ]
    
    # Format claims for response
    claims_data = [
        {
            "statement": c.statement,
            "evidence_provided": c.evidence_provided,
            "evidence_quality": c.evidence_quality,
            "is_overstated": c.is_overstated,
            "scope_concerns": c.scope_concerns,
            "citations_needed": c.citations_needed
        }
        for c in result.claims
    ]
    
    # Format methodology for response
    methodology_data = None
    if result.methodology:
        methodology_data = {
            "design_type": result.methodology.design_type,
            "strengths": result.methodology.strengths,
            "weaknesses": result.methodology.weaknesses,
            "sample_adequacy": result.methodology.sample_adequacy,
            "controls_present": result.methodology.controls_present,
            "reproducibility": result.methodology.reproducibility,
            "overall_rigor": result.methodology.overall_rigor
        }
    
    return {
        "type": "paper_analysis",
        "premises": premises_data,
        "gaps": gaps_data,
        "claims": claims_data,
        "methodology": methodology_data,
        "overall_assessment": result.overall_assessment,
        "key_strengths": result.key_strengths,
        "key_concerns": result.key_concerns,
        "recommendations": result.recommendations
    }


# ========================================
# Routes
# ========================================

@app.route("/")
def index():
    """Main chat interface."""
    return render_template("index.html")


@app.route("/paper-workflow")
def paper_workflow_page():
    """Paper workflow page for analysis and generation."""
    return render_template("paper_workflow.html")


@app.route("/api/health")
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "gemini_available": gemini.is_available,
        "rag_available": get_rag_system().is_available,
        "database": "connected"
    })


@app.route("/api/chat", methods=["POST"])
@limiter.limit("30 per minute")
def chat():
    """
    Main chat endpoint for processing user queries.
    
    Accepts a query and returns the E-S audit result in natural language.
    Rate limited to 30 requests per minute.
    """
    try:
        data = request.get_json()
        
        if not data or "message" not in data:
            return jsonify({
                "error": "No message provided",
                "type": "error"
            }), 400
        
        message = data["message"]
        
        # Security: Input length validation
        if not isinstance(message, str):
            return jsonify({
                "error": "Message must be a string",
                "type": "error"
            }), 400
        
        if len(message) > MAX_MESSAGE_LENGTH:
            return jsonify({
                "error": f"Message too long. Maximum length is {MAX_MESSAGE_LENGTH} characters.",
                "type": "error"
            }), 400
        
        if len(message.strip()) == 0:
            return jsonify({
                "error": "Message cannot be empty",
                "type": "error"
            }), 400
        
        context = data.get("context", {})
        
        # Check if this is a simple greeting
        if is_greeting(message):
            return jsonify({
                "type": "assistant",
                "content": get_greeting_response(),
                "needs_input": True
            })
        
        # Check for API availability
        if not gemini.is_available:
            return jsonify({
                "type": "assistant",
                "content": "I'm not fully configured yet. Please add a Gemini API key to the .env file to enable the analysis features.",
                "needs_input": True,
                "setup_required": True
            })
        
        # Detect mode from message prefix
        mode = "verify"  # default
        clean_message = message
        
        if message.startswith("[VERIFY] "):
            mode = "verify"
            clean_message = message[9:]
        elif message.startswith("[PREMISES] "):
            mode = "premises"
            clean_message = message[11:]
        elif message.startswith("[GAPS] "):
            mode = "gaps"
            clean_message = message[7:]
        elif message.startswith("[EXPLAIN] "):
            mode = "explain"
            clean_message = message[10:]
        elif message.startswith("[ANALYZE] "):
            mode = "analyze"
            clean_message = message[10:]
        
        # Route based on mode
        if mode == "analyze":
            # Full paper analysis - no academic search needed
            response = run_async(handle_paper_analysis(clean_message))
        elif mode == "premises":
            # Enhanced premise analysis on provided text
            response = run_async(handle_paper_analysis(clean_message))
            # Return just premises section
            response = {
                "type": "premise_analysis",
                "explicit_premises": [p["content"] for p in response.get("premises", {}).get("explicit", [])],
                "hidden_premises": [p["content"] for p in response.get("premises", {}).get("hidden", [])],
                "theoretical_premises": [p["content"] for p in response.get("premises", {}).get("theoretical", [])],
                "methodological_premises": [p["content"] for p in response.get("premises", {}).get("methodological", [])],
                "questionable_premises": [
                    p["content"] for p in response.get("premises", {}).get("explicit", []) + 
                    response.get("premises", {}).get("hidden", []) if p.get("concerns")
                ],
                "summary": response.get("premises", {}).get("summary", "")
            }
        elif mode == "gaps":
            # Enhanced gap analysis on provided text
            response = run_async(handle_paper_analysis(clean_message))
            # Return just gaps section
            response = {
                "type": "gap_analysis",
                "known_summary": "Analysis based on provided text",
                "gaps": response.get("gaps", []),
                "suggested_approaches": [g.get("how_to_address", "") for g in response.get("gaps", [])[:3]]
            }
        elif mode == "explain":
            sources = run_async(academic_searcher.search(clean_message, limit_per_source=3))
            response = run_async(handle_explanation(clean_message, sources))
        else:
            # Verify mode - use direct verification
            response = run_async(handle_direct_verification(clean_message))
        
        # Save to history if it's an audit result
        if response.get("type") == "audit_result":
            try:
                db.save_chat_result(clean_message, response)
            except Exception as save_err:
                logger.warning(f"Failed to save to history: {save_err}")
        
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        return jsonify({
            "type": "error",
            "content": "I encountered an error while processing your request. Please try again.",
            "error_details": str(e) if settings.flask_debug else None
        }), 500


@app.route("/api/upload", methods=["POST"])
@limiter.limit("10 per hour")
def upload_pdf():
    """
    Upload a PDF document to the knowledge base.
    Rate limited to 10 uploads per hour.
    """
    try:
        if "file" not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files["file"]
        
        if file.filename == "":
            return jsonify({"error": "No file selected"}), 400
        
        if not file.filename.lower().endswith(".pdf"):
            return jsonify({"error": "Only PDF files are supported"}), 400
        
        # Save the file
        filename = secure_filename(file.filename)
        upload_path = pdf_processor.upload_dir / filename
        file.save(str(upload_path))
        
        # Process the PDF
        source = run_async(pdf_processor.process_pdf(str(upload_path)))
        
        if source and hasattr(source, "_full_text"):
            # Add to RAG system
            get_rag_system().add_source(source, source._full_text)
            
            return jsonify({
                "success": True,
                "message": f"Document '{source.title}' has been added to the knowledge base.",
                "source_id": source.id
            })
        else:
            return jsonify({
                "error": "Could not extract text from PDF"
            }), 400
            
    except Exception as e:
        logger.error(f"Upload error: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route("/api/paper-workflow", methods=["POST"])
@limiter.limit("10 per minute")
def paper_workflow_endpoint():
    """
    Paper workflow endpoint for mission-critical paper analysis and generation.
    
    Modes:
    - ANALYZE: Verify claims in provided paper text or PDF
    - GENERATE: Interview-based paper generation with verification
    
    Rate limited to 10 requests per minute (verification is API-intensive).
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No data provided", "type": "error"}), 400
        
        action = data.get("action", "analyze")
        
        # ANALYZE MODE
        if action == "analyze":
            paper_text = data.get("paper_text", "")
            pdf_path = data.get("pdf_path")
            
            # Extract text from PDF if provided
            if pdf_path and not paper_text:
                paper_text = run_async(paper_workflow.extract_text_from_pdf(pdf_path))
                if not paper_text:
                    return jsonify({
                        "error": "Could not extract text from PDF",
                        "type": "error"
                    }), 400
            
            if not paper_text:
                return jsonify({
                    "error": "No paper text or PDF provided",
                    "type": "error"
                }), 400
            
            # Run analysis
            report = run_async(paper_workflow.analyze_paper(paper_text))
            
            return jsonify({
                "type": "paper_analysis_report",
                "total_claims": report.total_claims,
                "supported_claims": report.supported_claims,
                "unsupported_claims": report.unsupported_claims,
                "uncertain_claims": report.uncertain_claims,
                "overall_reliability": report.overall_reliability,
                "recommendations": report.recommendations,
                "claims": [
                    {
                        "original": c.original_claim,
                        "status": c.status.value,
                        "confidence": c.confidence,
                        "sources": c.sources,
                        "explanation": c.explanation,
                        "flagged_text": c.flagged_text,
                        "alternatives": c.suggested_alternatives
                    }
                    for c in report.claims
                ]
            })
        
        # GENERATE MODE - Start Interview
        elif action == "start_interview":
            question, state = run_async(paper_workflow.start_interview())
            return jsonify({
                "type": "interview_question",
                "question": question,
                "state": {
                    "topic": state.topic,
                    "problem_statement": state.problem_statement,
                    "is_complete": state.is_complete,
                    "questions_asked": len(state.questions_asked)
                }
            })
        
        # GENERATE MODE - Continue Interview
        elif action == "continue_interview":
            response = data.get("response", "")
            state_data = data.get("state", {})
            
            # Reconstruct state
            from ..core.paper_workflow import InterviewState
            state = InterviewState(
                topic=state_data.get("topic", ""),
                user_knowledge=state_data.get("user_knowledge", ""),
                problem_statement=state_data.get("problem_statement", ""),
                audience=state_data.get("audience", ""),
                methodology_notes=state_data.get("methodology_notes", ""),
                questions_asked=state_data.get("questions_asked", []),
                answers=state_data.get("answers", []),
                is_complete=state_data.get("is_complete", False)
            )
            
            next_q, updated_state = run_async(paper_workflow.continue_interview(response, state))
            
            return jsonify({
                "type": "interview_question" if not updated_state.is_complete else "interview_complete",
                "question": next_q if not updated_state.is_complete else None,
                "message": next_q if updated_state.is_complete else None,
                "state": {
                    "topic": updated_state.topic,
                    "problem_statement": updated_state.problem_statement,
                    "user_knowledge": updated_state.user_knowledge,
                    "audience": updated_state.audience,
                    "methodology_notes": updated_state.methodology_notes,
                    "questions_asked": updated_state.questions_asked,
                    "answers": updated_state.answers,
                    "is_complete": updated_state.is_complete
                }
            })
        
        # GENERATE MODE - Generate Paper
        elif action == "generate_paper":
            state_data = data.get("state", {})
            
            from ..core.paper_workflow import InterviewState
            state = InterviewState(
                topic=state_data.get("topic", ""),
                user_knowledge=state_data.get("user_knowledge", ""),
                problem_statement=state_data.get("problem_statement", ""),
                audience=state_data.get("audience", ""),
                methodology_notes=state_data.get("methodology_notes", ""),
                questions_asked=state_data.get("questions_asked", []),
                answers=state_data.get("answers", []),
                is_complete=True
            )
            
            paper = run_async(paper_workflow.generate_paper(state))
            
            return jsonify({
                "type": "generated_paper",
                "title": paper.title,
                "overall_confidence": paper.overall_confidence,
                "total_claims_verified": paper.total_claims_verified,
                "total_claims_flagged": paper.total_claims_flagged,
                "warnings": paper.warnings,
                "sections": [
                    {
                        "name": s.section_name,
                        "content": s.content,
                        "claims_verified": s.claims_verified,
                        "claims_flagged": s.claims_flagged,
                        "flagged_statements": s.flagged_statements
                    }
                    for s in paper.sections
                ]
            })
        
        else:
            return jsonify({
                "error": f"Unknown action: {action}. Use 'analyze', 'start_interview', 'continue_interview', or 'generate_paper'",
                "type": "error"
            }), 400
            
    except Exception as e:
        logger.error(f"Paper workflow error: {e}", exc_info=True)
        return jsonify({
            "type": "error",
            "error": str(e) if settings.flask_debug else "Paper workflow failed"
        }), 500

@app.route("/api/history")
def get_history():
    """Get recent audit history."""
    try:
        limit = request.args.get("limit", 10, type=int)
        audits = db.get_recent_audits(limit)
        return jsonify({"audits": audits})
    except Exception as e:
        logger.error(f"History error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/stats")
def get_stats():
    """Get system statistics."""
    try:
        stats = db.get_statistics()
        return jsonify(stats)
    except Exception as e:
        logger.error(f"Stats error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/history/<audit_id>")
def get_audit_by_id(audit_id: str):
    """Get a specific audit by ID."""
    try:
        audit = db.get_audit(audit_id)
        if audit:
            # Robust attribute access for backward compatibility
            confidence = getattr(audit, 'overall_confidence', None) or getattr(audit, 'confidence', 0) or 0
            content = getattr(audit, 'conclusion', '') or getattr(audit, 'reasoning_summary', '') or getattr(audit, 'summary', '')
            evidence = getattr(audit, 'key_evidence', []) or []
            
            # Build query from entity/projection if available
            query = ""
            if hasattr(audit, 'entity') and audit.entity:
                query = getattr(audit.entity, 'description', '')
            if hasattr(audit, 'projection') and audit.projection:
                proj_desc = getattr(audit.projection, 'description', '')
                if proj_desc:
                    query = f"{query} - {proj_desc}" if query else proj_desc
            
            return jsonify({
                "type": "audit_result",
                "success": getattr(audit, 'success', False),
                "confidence": int(confidence * 100) if confidence else 0,
                "content": content or "No summary available.",
                "evidence": evidence,
                "knowledge_gaps": [],
                "query": query or "Historical Analysis"
            })
        return jsonify({"error": "Audit not found"}), 404
    except Exception as e:
        logger.error(f"Get audit error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/history/<audit_id>", methods=["DELETE"])
def delete_audit(audit_id: str):
    """Delete an audit from history."""
    try:
        db.delete_audit(audit_id)
        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Delete audit error: {e}")
        return jsonify({"error": str(e)}), 500


# ========================================
# Helper Functions
# ========================================

def is_greeting(message: str) -> bool:
    """Check if the message is a simple greeting."""
    greetings = ["hello", "hi", "hey", "good morning", "good afternoon", 
                 "good evening", "what's up", "sup", "howdy"]
    return message.lower().strip() in greetings


def get_greeting_response() -> str:
    """Get a friendly greeting response."""
    return """Hello! I'm here to help you analyze questions using rigorous logical verification.

You can ask me complex questions about any domain, and I'll:
• Search academic literature for relevant evidence
• Identify governing laws and conditions
• Assess stability over your specified timeframe
• Provide a verified conclusion with supporting evidence

**Examples of what you can ask:**
- "Will this medication remain effective for treating depression over 6 months?"
- "Can we expect this business model to remain viable for 5 years?"
- "Will this engineering design maintain safety margins for the product lifecycle?"

Upload relevant PDFs to improve my analysis, or just ask your question!"""


def format_audit_response(result: AuditResult) -> dict:
    """Format an audit result for the chat interface."""
    response = {
        "type": "audit_result",
        "success": result.success,
        "content": result.conclusion,
        "audit_id": result.id,
        "confidence": round(result.overall_confidence * 100),
        "needs_review": result.needs_human_review
    }
    
    # Add reasoning if available
    if result.reasoning_summary:
        response["reasoning"] = result.reasoning_summary
    
    # Add key evidence
    if result.key_evidence:
        response["evidence"] = result.key_evidence
    
    # Add counter-examples if any
    if result.counter_examples:
        response["risks"] = [
            {
                "description": ce.description,
                "impact": ce.impact
            }
            for ce in result.counter_examples[:3]
        ]
    
    # Add failure details if failed
    if not result.success and result.failure_code:
        response["failure_reason"] = get_failure_explanation(result.failure_code.value)
    
    # Analyze gaps in theory/literature
    gaps = gap_analyzer.analyze_audit(result)
    if gaps:
        response["knowledge_gaps"] = [
            {
                "type": g.gap_type.value.replace("_", " ").title(),
                "description": g.description,
                "research_question": g.research_question,
                "severity": g.severity
            }
            for g in gaps[:5]  # Top 5 gaps
        ]
    
    # Check if we need more information
    if result.needs_human_review:
        response["needs_input"] = True
        response["clarification_needed"] = result.human_review_reasons
    
    return response


def get_failure_explanation(failure_code: str) -> str:
    """Get a user-friendly explanation for a failure code."""
    explanations = {
        "instantiation_failure": 
            "I couldn't confirm that the subject has the required characteristics "
            "for this type of analysis.",
        "stability_unwarranted":
            "The stability of the subject over the specified timeframe couldn't "
            "be verified with sufficient confidence.",
        "conditions_failure":
            "Some required environmental or situational conditions may not hold "
            "during the projection period.",
        "laws_unstable":
            "The governing principles in this domain may change during the "
            "specified timeframe.",
        "insufficient_data":
            "There isn't enough reliable information available to make this "
            "assessment."
    }
    return explanations.get(failure_code, "The analysis could not be completed.")


# ========================================
# Main Entry Point
# ========================================

def create_app():
    """Create and configure the Flask app."""
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=settings.flask_debug
    )
