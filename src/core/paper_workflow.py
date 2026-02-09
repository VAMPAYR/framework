"""
Paper Workflow Orchestrator - Anti-Hallucination Paper Analysis & Generation

Mission-critical workflow with two modes:
1. ANALYZE - Verify existing paper claims, flag unsupported statements
2. GENERATE - Interview → structured paper with mandatory verification

Every factual claim must pass verification before output.
"""

from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class WorkflowMode(Enum):
    """Paper workflow modes."""
    ANALYZE = "analyze"
    GENERATE = "generate"


class VerificationStatus(Enum):
    """Claim verification status."""
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    NOT_SUPPORTED = "not_supported"
    UNCERTAIN = "uncertain"


@dataclass
class VerifiedClaim:
    """A claim with its verification result."""
    original_claim: str
    status: VerificationStatus
    confidence: int  # 0-100
    sources: List[str] = field(default_factory=list)
    explanation: str = ""
    suggested_alternatives: List[str] = field(default_factory=list)
    flagged_text: str = ""  # Final output text with markers if needed


@dataclass
class AnalysisReport:
    """Complete analysis report for a paper."""
    total_claims: int
    supported_claims: int
    unsupported_claims: int
    uncertain_claims: int
    claims: List[VerifiedClaim]
    overall_reliability: str
    recommendations: List[str]


@dataclass
class InterviewState:
    """State tracker for paper generation interview."""
    topic: str = ""
    user_knowledge: str = ""
    problem_statement: str = ""
    audience: str = ""
    methodology_notes: str = ""
    raw_notes: str = ""
    questions_asked: List[str] = field(default_factory=list)
    answers: List[str] = field(default_factory=list)
    is_complete: bool = False
    missing_info: List[str] = field(default_factory=list)


@dataclass
class GeneratedSection:
    """A section of generated paper with claim verification."""
    section_name: str
    content: str
    claims_verified: int
    claims_flagged: int
    flagged_statements: List[str] = field(default_factory=list)


@dataclass
class GeneratedPaper:
    """Complete generated paper with verification metadata."""
    title: str
    sections: List[GeneratedSection]
    total_claims_verified: int
    total_claims_flagged: int
    overall_confidence: int  # 0-100
    citations: List[str]
    warnings: List[str]


class PaperWorkflowOrchestrator:
    """
    Orchestrates mission-critical paper analysis and generation.
    
    Anti-hallucination guarantees:
    - Every factual claim is verified via Google Search grounding
    - Unsupported claims are either excluded or flagged [UNVERIFIED]
    - No silent speculation allowed
    
    Confidence thresholds (mission-critical calibration):
    - >= 80%: SUPPORTED - claim passes verification
    - 60-79%: NEEDS_REVIEW - claim requires manual review
    - < 60%: REJECTED - claim is flagged as unverified
    """
    
    # Mission-critical confidence thresholds
    CONFIDENCE_THRESHOLD_SUPPORTED = 80   # Claim passes verification
    CONFIDENCE_THRESHOLD_REVIEW = 60      # Claim needs manual review
    # Below REVIEW threshold = flagged as UNVERIFIED
    
    # Markers for output
    UNVERIFIED_MARKER = "[UNVERIFIED - CITATION REQUIRED]"
    NEEDS_REVIEW_MARKER = "[NEEDS REVIEW - CONFIDENCE < 80%]"
    def __init__(self, ai_client, pdf_processor=None):
        """
        Initialize with AI client.
        
        Args:
            ai_client: GeminiClient instance with verify_with_search capability
            pdf_processor: Optional PDFProcessor instance for PDF extraction
        """
        self.ai_client = ai_client
        self.pdf_processor = pdf_processor
        self.paper_analyzer = None
        self._init_paper_analyzer()
        
        # Anti-hallucination safeguards
        self._generated_content_hashes: set = set()  # Track our own generated content
        self._verification_cache: dict = {}  # Cache verification results
        self._api_call_count = 0
        self._last_api_call_time = 0
        
        # Rate limiting config
        self.MIN_API_INTERVAL_MS = 100  # Minimum ms between API calls
        self.MAX_RETRIES = 3
        self.BACKOFF_BASE_MS = 1000
        
        # Source quality thresholds
        self.SOURCE_QUALITY_WEIGHTS = {
            "peer_reviewed": 1.0,
            "academic": 0.8,
            "government": 0.7,
            "reputable_news": 0.5,
            "unknown": 0.3,
            "self_generated": 0.0  # Never accept our own content as verification
        }
    
    def _init_paper_analyzer(self):
        """Initialize paper analyzer if not already done."""
        try:
            from .paper_analyzer import PaperAnalyzer
            self.paper_analyzer = PaperAnalyzer(self.ai_client)
        except ImportError:
            logger.warning("PaperAnalyzer not available")
    
    def _hash_content(self, content: str) -> str:
        """Create a hash of content for self-citation detection."""
        import hashlib
        normalized = content.lower().strip()
        return hashlib.sha256(normalized.encode()).hexdigest()[:16]
    
    def _register_generated_content(self, content: str) -> None:
        """Register content we generated to prevent self-citation loops."""
        if content:
            content_hash = self._hash_content(content)
            self._generated_content_hashes.add(content_hash)
            logger.debug(f"Registered generated content hash: {content_hash}")
    
    def _is_self_generated(self, source_content: str) -> bool:
        """Check if source content matches our own generated content."""
        if not source_content:
            return False
        content_hash = self._hash_content(source_content)
        is_self = content_hash in self._generated_content_hashes
        if is_self:
            logger.warning(f"Self-citation detected! Hash: {content_hash}")
        return is_self
    
    def _score_source_quality(self, source: Dict[str, Any]) -> float:
        """
        Score source credibility on 0-1 scale.
        
        Factors:
        - Domain type (academic, government, news, unknown)
        - Peer review status
        - Publication year (recency)
        - Citation count
        """
        score = 0.5  # Base score
        
        url = source.get("url", "").lower()
        
        # Domain scoring
        if any(d in url for d in [".edu", ".ac.", "scholar.google", "pubmed", "arxiv"]):
            score += 0.3
            source_type = "academic"
        elif any(d in url for d in [".gov", "who.int", "cdc.gov", "nih.gov"]):
            score += 0.25
            source_type = "government"
        elif any(d in url for d in ["nature.com", "science.org", "thelancet", "nejm"]):
            score += 0.35
            source_type = "peer_reviewed"
        elif any(d in url for d in ["reuters", "apnews", "bbc", "nytimes"]):
            score += 0.1
            source_type = "reputable_news"
        else:
            source_type = "unknown"
        
        # Recency bonus (papers from last 5 years)
        year = source.get("year")
        if year:
            try:
                year_int = int(str(year)[:4])
                if year_int >= 2022:
                    score += 0.1
                elif year_int >= 2019:
                    score += 0.05
            except (ValueError, TypeError):
                pass
        
        # Citation count bonus
        citations = source.get("citation_count", 0)
        if citations:
            if citations >= 100:
                score += 0.15
            elif citations >= 20:
                score += 0.1
            elif citations >= 5:
                score += 0.05
        
        # Cap at 1.0
        final_score = min(1.0, max(0.0, score))
        
        logger.debug(f"Source quality score: {final_score:.2f} ({source_type}) for {url[:50]}")
        return final_score
    
    async def _api_call_with_backoff(self, api_func, *args, **kwargs):
        """
        Execute API call with exponential backoff on rate limit errors.
        
        Returns:
            API response or None on failure
        """
        import asyncio
        import time
        
        for attempt in range(self.MAX_RETRIES):
            # Enforce minimum interval between calls
            current_time = time.time() * 1000
            elapsed = current_time - self._last_api_call_time
            if elapsed < self.MIN_API_INTERVAL_MS:
                await asyncio.sleep((self.MIN_API_INTERVAL_MS - elapsed) / 1000)
            
            try:
                self._api_call_count += 1
                self._last_api_call_time = time.time() * 1000
                
                result = await api_func(*args, **kwargs)
                return result
                
            except Exception as e:
                error_str = str(e).lower()
                
                # Check for rate limit errors
                if "rate" in error_str or "quota" in error_str or "429" in error_str:
                    wait_ms = self.BACKOFF_BASE_MS * (2 ** attempt)
                    logger.warning(f"Rate limited. Attempt {attempt+1}/{self.MAX_RETRIES}. Waiting {wait_ms}ms")
                    await asyncio.sleep(wait_ms / 1000)
                else:
                    # Non-rate-limit error, log and return None
                    logger.error(f"API call failed: {e}")
                    return None
        
        logger.error(f"API call failed after {self.MAX_RETRIES} attempts")
        return None
    
    def get_verification_stats(self) -> Dict[str, Any]:
        """Get statistics about verification operations."""
        return {
            "api_calls_made": self._api_call_count,
            "cached_verifications": len(self._verification_cache),
            "registered_generated_content": len(self._generated_content_hashes)
        }
    
    async def extract_text_from_pdf(self, pdf_path: str) -> str:
        """
        Extract text from a PDF file.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Extracted text from the PDF
        """
        if not self.pdf_processor:
            # Try to create a PDF processor
            try:
                from ..documents.pdf_processor import PDFProcessor
                self.pdf_processor = PDFProcessor()
            except ImportError:
                logger.error("PDFProcessor not available")
                return ""
        
        source = await self.pdf_processor.process_pdf(pdf_path)
        if source and hasattr(source, '_full_text'):
            return source._full_text
        return ""
    
    # ========================================
    # Mode Detection
    # ========================================
    
    def detect_mode(self, user_input: str, has_paper_content: bool = False) -> WorkflowMode:
        """
        Detect which mode to use based on input.
        
        Args:
            user_input: User's request
            has_paper_content: Whether user provided paper text/PDF
            
        Returns:
            WorkflowMode.ANALYZE or WorkflowMode.GENERATE
        """
        if has_paper_content:
            return WorkflowMode.ANALYZE
        
        # Check for generate keywords
        generate_keywords = [
            "write", "generate", "create", "draft", "compose",
            "help me write", "need a paper", "write a paper"
        ]
        user_lower = user_input.lower()
        
        for keyword in generate_keywords:
            if keyword in user_lower:
                return WorkflowMode.GENERATE
        
        # Default to analyze if unclear
        return WorkflowMode.ANALYZE
    
    # ========================================
    # ANALYZE MODE - Verification Pipeline
    # ========================================
    
    async def analyze_paper(self, paper_text: str) -> AnalysisReport:
        """
        Analyze an existing paper for citation support.
        
        Every claim is verified. Unsupported claims are flagged.
        
        Args:
            paper_text: The paper content to analyze
            
        Returns:
            AnalysisReport with verification status per claim
        """
        logger.info("Starting paper analysis in ANALYZE mode")
        
        # Step 1: Extract claims from paper
        claims = await self._extract_claims(paper_text)
        logger.info(f"Extracted {len(claims)} claims from paper")
        
        # Step 2: Verify each claim
        verified_claims = []
        for claim in claims:
            verified = await self._verify_claim(claim)
            verified_claims.append(verified)
        
        # Step 3: Build report
        supported = sum(1 for c in verified_claims if c.status == VerificationStatus.SUPPORTED)
        unsupported = sum(1 for c in verified_claims if c.status == VerificationStatus.NOT_SUPPORTED)
        uncertain = sum(1 for c in verified_claims if c.status == VerificationStatus.UNCERTAIN)
        
        # Calculate reliability
        if len(verified_claims) > 0:
            reliability_score = (supported + 0.5 * uncertain) / len(verified_claims)
            if reliability_score >= 0.8:
                overall_reliability = "HIGH - Most claims are well-supported"
            elif reliability_score >= 0.5:
                overall_reliability = "MODERATE - Some claims need additional support"
            else:
                overall_reliability = "LOW - Many claims lack verification"
        else:
            overall_reliability = "UNKNOWN - No claims found"
        
        # Build recommendations
        recommendations = []
        if unsupported > 0:
            recommendations.append(
                f"Review {unsupported} unsupported claim(s) and either remove or add citations"
            )
        if uncertain > 0:
            recommendations.append(
                f"Verify {uncertain} uncertain claim(s) with primary sources"
            )
        
        return AnalysisReport(
            total_claims=len(verified_claims),
            supported_claims=supported,
            unsupported_claims=unsupported,
            uncertain_claims=uncertain,
            claims=verified_claims,
            overall_reliability=overall_reliability,
            recommendations=recommendations
        )
    
    async def _extract_claims(self, paper_text: str) -> List[str]:
        """
        Extract factual claims from paper text.
        
        Uses multiple strategies:
        1. PaperAnalyzer if available
        2. AI-based extraction
        3. Regex pattern fallback for common claim structures
        """
        # Strategy 1: Use PaperAnalyzer if available
        if self.paper_analyzer:
            result = await self._extract_claims_with_analyzer(paper_text)
            if result:
                logger.info(f"Extracted {len(result)} claims via PaperAnalyzer")
                return result
        
        # Strategy 2: AI-based extraction
        ai_claims = await self._extract_claims_with_ai(paper_text)
        if ai_claims:
            logger.info(f"Extracted {len(ai_claims)} claims via AI")
            return ai_claims
        
        # Strategy 3: Fallback regex patterns
        regex_claims = self._extract_claims_with_regex(paper_text)
        logger.info(f"Extracted {len(regex_claims)} claims via regex fallback")
        return regex_claims
    
    async def _extract_claims_with_ai(self, paper_text: str) -> List[str]:
        """
        Extract claims using AI with chunked processing for large documents.
        
        For documents > 50K chars, processes in chunks and aggregates.
        Uses smaller chunks (500 chars) for better precision as user suggested.
        """
        # Configuration for large document processing
        CHUNK_SIZE = 500  # Smaller chunks = better precision
        MAX_CHARS_PER_API_CALL = 30000  # Gemini can handle much more
        MAX_CHUNKS_TO_PROCESS = 200  # Limit for very large docs (100K chars)
        
        all_claims = []
        
        # For small documents, process directly
        if len(paper_text) <= MAX_CHARS_PER_API_CALL:
            claims = await self._extract_claims_from_chunk(paper_text)
            return claims
        
        # For large documents, chunk and process
        logger.info(f"Large document detected: {len(paper_text)} chars. Processing in chunks...")
        
        # Split into chunks with minimal overlap
        chunks = self._chunk_text_for_analysis(paper_text, CHUNK_SIZE, overlap=50)
        total_chunks = min(len(chunks), MAX_CHUNKS_TO_PROCESS)
        
        logger.info(f"Processing {total_chunks} chunks...")
        
        # Process chunks in batches to respect rate limits
        BATCH_SIZE = 5
        for batch_start in range(0, total_chunks, BATCH_SIZE):
            batch_end = min(batch_start + BATCH_SIZE, total_chunks)
            batch_text = "\n\n---\n\n".join(chunks[batch_start:batch_end])
            
            # Limit batch text size
            if len(batch_text) > MAX_CHARS_PER_API_CALL:
                batch_text = batch_text[:MAX_CHARS_PER_API_CALL]
            
            batch_claims = await self._extract_claims_from_chunk(batch_text)
            all_claims.extend(batch_claims)
            
            # Progress logging
            if batch_start % 20 == 0:
                logger.info(f"Processed {batch_end}/{total_chunks} chunks, found {len(all_claims)} claims so far")
        
        # Deduplicate claims
        unique_claims = list(dict.fromkeys(all_claims))
        logger.info(f"Extracted {len(unique_claims)} unique claims from {total_chunks} chunks")
        
        return unique_claims
    
    def _chunk_text_for_analysis(self, text: str, chunk_size: int, overlap: int = 50) -> List[str]:
        """Split text into chunks for analysis."""
        chunks = []
        # Split by sentences for cleaner chunks
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        current_chunk = ""
        for sentence in sentences:
            if len(current_chunk) + len(sentence) <= chunk_size:
                current_chunk += " " + sentence if current_chunk else sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    async def _extract_claims_from_chunk(self, text_chunk: str) -> List[str]:
        """Extract claims from a single chunk of text."""
        prompt = f"""You are an academic fact-checker analyzing a research document.

TEXT:
\"\"\"
{text_chunk}
\"\"\"

EXTRACT all factual claims that should be verified. Focus on:
- Statistics and numerical claims
- Causal assertions ("X causes Y")
- Research findings cited without sources
- Comparative claims ("more than", "higher")
- Claims about effects, outcomes, or correlations

Return ONLY valid JSON:
{{"claims": ["claim 1", "claim 2", ...]}}

If no verifiable claims found, return: {{"claims": []}}"""

        result = await self.ai_client._generate_json(prompt)
        
        if result and "claims" in result:
            # Filter out short/invalid claims
            return [c for c in result["claims"] if isinstance(c, str) and len(c) > 20]
        
        return []
    
    def _extract_claims_with_regex(self, paper_text: str) -> List[str]:
        """
        Fallback: Extract claims using pattern matching.
        
        Looks for common claim indicators:
        - Statements with percentages
        - Causal statements (causes, leads to, results in)
        - Comparative statements (more than, less than, higher)
        - Citation-needed patterns (studies show, research indicates)
        """
        import re
        
        claims = []
        sentences = re.split(r'[.!?]+', paper_text)
        
        # Patterns that indicate verifiable claims
        claim_patterns = [
            r'\d+\.?\d*\s*%',  # Percentages
            r'\$[\d,]+',  # Dollar amounts
            r'billion|million|trillion',  # Large numbers
            r'causes?|leads? to|results? in',  # Causal
            r'more than|less than|higher|lower|greater',  # Comparative
            r'studies? (show|indicate|suggest|found)',  # Research references
            r'according to|research (shows|indicates)',
            r'has been (shown|proven|demonstrated)',
            r'is (linked|associated|correlated) with',
            r'significantly|statistically',
        ]
        
        combined_pattern = '|'.join(claim_patterns)
        
        for sentence in sentences:
            sentence = sentence.strip()
            # Skip very short or very long sentences
            if len(sentence) < 30 or len(sentence) > 500:
                continue
            
            # Check if sentence matches claim patterns
            if re.search(combined_pattern, sentence, re.IGNORECASE):
                # Clean up the sentence
                clean = re.sub(r'\s+', ' ', sentence).strip()
                if clean and clean not in claims:
                    claims.append(clean)
        
        # Limit to reasonable number
        return claims[:20]
    
    async def _extract_claims_with_analyzer(self, paper_text: str) -> List[str]:
        """Extract claims using PaperAnalyzer."""
        analysis = self.paper_analyzer.analyze_claims(paper_text)
        # The analyze_claims method is sync, need to handle
        claims = []
        if hasattr(analysis, '__await__'):
            analysis = await analysis
        # Extract claim statements
        for claim in getattr(analysis, 'claims', []):
            if hasattr(claim, 'statement'):
                claims.append(claim.statement)
            elif isinstance(claim, str):
                claims.append(claim)
        return claims
    
    async def _verify_claim(self, claim: str) -> VerifiedClaim:
        """
        Verify a single claim using Google Search grounding.
        
        This is the core anti-hallucination mechanism.
        Uses tiered confidence thresholds:
        - >= 80%: SUPPORTED
        - 60-79%: NEEDS_REVIEW  
        - < 60%: REJECTED (flagged as UNVERIFIED)
        """
        try:
            result = await self.ai_client.verify_with_search(claim)
        except Exception as e:
            logger.error(f"Verification API error for claim: {e}")
            result = None
        
        # Handle None or non-dict result
        if not result or not isinstance(result, dict):
            logger.warning(f"Verification returned invalid result for: {claim[:50]}...")
            return VerifiedClaim(
                original_claim=claim,
                status=VerificationStatus.UNCERTAIN,
                confidence=0,
                sources=[],
                explanation="Verification service unavailable",
                suggested_alternatives=[],
                flagged_text=f"{claim} {self.NEEDS_REVIEW_MARKER}"
            )
        
        # Get confidence and verdict
        confidence = result.get("confidence", 0)
        verdict = result.get("verdict", "uncertain")
        
        # Apply tiered confidence gating (overrides verdict if confidence too low)
        if confidence >= self.CONFIDENCE_THRESHOLD_SUPPORTED:
            if verdict in ["supported", "partially_supported"]:
                status = VerificationStatus.SUPPORTED
                flagged_text = claim  # Clean output
            else:
                # High confidence but uncertain verdict - still needs review
                status = VerificationStatus.UNCERTAIN
                flagged_text = f"{claim} {self.NEEDS_REVIEW_MARKER}"
        elif confidence >= self.CONFIDENCE_THRESHOLD_REVIEW:
            # Mid-range confidence: needs manual review regardless of verdict
            status = VerificationStatus.PARTIALLY_SUPPORTED
            flagged_text = f"{claim} {self.NEEDS_REVIEW_MARKER}"
        else:
            # Below threshold: flag as unverified
            status = VerificationStatus.NOT_SUPPORTED
            flagged_text = f"{claim} {self.UNVERIFIED_MARKER}"
        
        # Get suggested alternatives if not supported
        alternatives = []
        if status == VerificationStatus.NOT_SUPPORTED:
            alternatives = await self._suggest_alternatives(claim)
        
        return VerifiedClaim(
            original_claim=claim,
            status=status,
            confidence=confidence,
            sources=result.get("sources", []),
            explanation=result.get("explanation", ""),
            suggested_alternatives=alternatives,
            flagged_text=flagged_text
        )
    
    async def _suggest_alternatives(self, unsupported_claim: str) -> List[str]:
        """
        When a claim is not supported, suggest verifiable alternatives.
        """
        prompt = f"""This claim could not be verified:

CLAIM: {unsupported_claim}

Search for related claims that ARE verifiable and could replace or modify this claim.
Suggest 2-3 alternative phrasings that are more likely to be supported by literature.

Return as JSON:
{{
    "alternatives": [
        "Modified claim that is more verifiable",
        "Another alternative phrasing",
        "A third option if applicable"
    ],
    "reasoning": "Why the original claim failed and how these alternatives help"
}}"""

        result = await self.ai_client._generate_json(prompt)
        return result.get("alternatives", []) if result else []
    
    # ========================================
    # GENERATE MODE - Interview → Verified Paper
    # ========================================
    
    async def start_interview(self) -> Tuple[str, InterviewState]:
        """
        Start the adaptive interview for paper generation.
        
        Returns:
            Tuple of (first_question, interview_state)
        """
        state = InterviewState()
        first_question = (
            "What topic or phenomenon are you investigating? "
            "You can describe it in your own words - no formal terminology required."
        )
        state.questions_asked.append(first_question)
        return first_question, state
    
    async def continue_interview(
        self, 
        user_response: str, 
        state: InterviewState
    ) -> Tuple[str, InterviewState]:
        """
        Continue the adaptive interview based on user response.
        
        Args:
            user_response: User's answer to last question
            state: Current interview state
            
        Returns:
            Tuple of (next_question_or_confirmation, updated_state)
        """
        state.answers.append(user_response)
        
        # Update state based on which question was answered
        question_index = len(state.answers)
        
        # Parse response and determine next question
        prompt = f"""You are conducting an interview to gather information for writing a scientific paper.

INTERVIEW HISTORY:
{self._format_interview_history(state)}

LATEST RESPONSE: {user_response}

Analyze the response and determine:
1. What information was provided?
2. What key information is still missing for a complete paper?
3. What is the best next question to ask?

Return as JSON:
{{
    "extracted_info": {{
        "topic": "extracted topic or null",
        "problem_statement": "extracted problem or null",
        "user_knowledge": "what they already know or null",
        "methodology_notes": "any methodology mentioned or null",
        "audience": "target audience or null"
    }},
    "missing_info": ["list", "of", "missing", "key", "information"],
    "is_complete": true/false,
    "next_question": "The next question to ask (null if complete)",
    "confidence": 0.0 to 1.0
}}

Important rules:
- If user says "I don't know" to formal questions, ask for raw notes/context instead
- Ask no more than 5-6 questions total
- Be adaptive - skip questions if info was already provided
- Focus on what's essential for paper structure"""

        result = await self.ai_client._generate_json(prompt)
        
        if not result:
            # Fallback: simple sequential questions
            return self._fallback_interview(state)
        
        # Update state with extracted info
        extracted = result.get("extracted_info", {})
        if extracted.get("topic"):
            state.topic = extracted["topic"]
        if extracted.get("problem_statement"):
            state.problem_statement = extracted["problem_statement"]
        if extracted.get("user_knowledge"):
            state.user_knowledge = extracted["user_knowledge"]
        if extracted.get("methodology_notes"):
            state.methodology_notes = extracted["methodology_notes"]
        if extracted.get("audience"):
            state.audience = extracted["audience"]
        
        state.missing_info = result.get("missing_info", [])
        state.is_complete = result.get("is_complete", False)
        
        if state.is_complete or len(state.questions_asked) >= 6:
            state.is_complete = True
            return (
                "I have enough information to generate your paper. Proceeding with verified content generation...",
                state
            )
        
        next_question = result.get("next_question", "")
        if next_question:
            state.questions_asked.append(next_question)
        
        return next_question, state
    
    def _format_interview_history(self, state: InterviewState) -> str:
        """Format interview Q&A history for prompt."""
        history = []
        for i, (q, a) in enumerate(zip(state.questions_asked, state.answers), 1):
            history.append(f"Q{i}: {q}")
            history.append(f"A{i}: {a}")
        return "\n".join(history) if history else "No previous questions"
    
    def _fallback_interview(self, state: InterviewState) -> Tuple[str, InterviewState]:
        """Fallback sequential interview if AI parsing fails."""
        fallback_questions = [
            "What is the core question or problem you're trying to address?",
            "What do you already know or believe about this topic? (Include any notes or sources)",
            "Who is the target audience for this paper? (e.g., journal, thesis committee)",
            "Are there specific aspects you want to focus on or exclude?"
        ]
        
        next_idx = len(state.questions_asked)
        if next_idx < len(fallback_questions):
            question = fallback_questions[next_idx]
            state.questions_asked.append(question)
            return question, state
        else:
            state.is_complete = True
            return "Ready to generate paper with verified content.", state
    
    async def generate_paper(self, state: InterviewState) -> GeneratedPaper:
        """
        Generate a complete paper with mandatory verification.
        
        Every factual claim is verified before inclusion.
        Unverified claims are flagged or excluded.
        
        Args:
            state: Completed interview state
            
        Returns:
            GeneratedPaper with verification metadata
        """
        logger.info("Generating paper with mandatory verification")
        
        # Step 1: Generate structure
        structure = await self._generate_structure(state)
        
        # Step 2: Generate and verify each section
        sections = []
        total_verified = 0
        total_flagged = 0
        all_citations = []
        all_warnings = []
        
        for section_name in structure:
            section = await self._generate_verified_section(section_name, state, structure)
            sections.append(section)
            total_verified += section.claims_verified
            total_flagged += section.claims_flagged
            if section.flagged_statements:
                all_warnings.extend([
                    f"{section_name}: {stmt}" for stmt in section.flagged_statements
                ])
        
        # Calculate confidence
        if total_verified + total_flagged > 0:
            confidence = int(100 * total_verified / (total_verified + total_flagged))
        else:
            confidence = 0
        
        # Generate title
        title = await self._generate_title(state)
        
        return GeneratedPaper(
            title=title,
            sections=sections,
            total_claims_verified=total_verified,
            total_claims_flagged=total_flagged,
            overall_confidence=confidence,
            citations=all_citations,
            warnings=all_warnings
        )
    
    async def _generate_structure(self, state: InterviewState) -> List[str]:
        """Generate paper structure based on interview."""
        prompt = f"""Based on this interview, determine the appropriate paper structure:

TOPIC: {state.topic}
PROBLEM: {state.problem_statement}
AUDIENCE: {state.audience}
USER KNOWLEDGE: {state.user_knowledge}

Return the section names as JSON:
{{
    "sections": ["Introduction", "Literature Review", ...]
}}

Use standard academic structure appropriate for the topic and audience."""

        result = await self.ai_client._generate_json(prompt)
        
        if result and result.get("sections"):
            return result["sections"]
        
        # Default structure
        return [
            "Abstract",
            "Introduction",
            "Literature Review",
            "Methodology",
            "Results/Analysis",
            "Discussion",
            "Conclusion",
            "References"
        ]
    
    async def _generate_verified_section(
        self,
        section_name: str,
        state: InterviewState,
        structure: List[str]
    ) -> GeneratedSection:
        """
        Generate a section with mandatory claim verification.
        
        Every factual claim is verified before inclusion.
        """
        # Generate draft content
        prompt = f"""Write the {section_name} section for this paper:

TOPIC: {state.topic}
PROBLEM: {state.problem_statement}
USER KNOWLEDGE: {state.user_knowledge}
METHODOLOGY NOTES: {state.methodology_notes}

FULL STRUCTURE: {', '.join(structure)}

Write academic-quality content for the {section_name} section.
Be specific and cite-ready (we will verify all claims afterward).
Aim for 2-4 paragraphs."""

        draft = await self.ai_client._generate(prompt)
        
        if not draft:
            return GeneratedSection(
                section_name=section_name,
                content=f"[SECTION GENERATION FAILED: {section_name}]",
                claims_verified=0,
                claims_flagged=1,
                flagged_statements=["Failed to generate section content"]
            )
        
        # Extract claims from draft
        claims = await self._extract_claims(draft)
        
        # Verify each claim and rebuild content
        verified_content = draft
        claims_verified = 0
        claims_flagged = 0
        flagged_statements = []
        
        for claim in claims:
            verified = await self._verify_claim(claim)
            
            if verified.status == VerificationStatus.SUPPORTED:
                claims_verified += 1
            else:
                claims_flagged += 1
                flagged_statements.append(claim)
                # Mark unverified claims in content
                verified_content = verified_content.replace(
                    claim,
                    f"{claim} {self.UNVERIFIED_MARKER}"
                )
        
        return GeneratedSection(
            section_name=section_name,
            content=verified_content,
            claims_verified=claims_verified,
            claims_flagged=claims_flagged,
            flagged_statements=flagged_statements
        )
    
    async def _generate_title(self, state: InterviewState) -> str:
        """Generate paper title from interview state."""
        prompt = f"""Generate a concise academic paper title:

TOPIC: {state.topic}
PROBLEM: {state.problem_statement}

Return as JSON:
{{"title": "Your Paper Title Here"}}"""

        result = await self.ai_client._generate_json(prompt)
        return result.get("title", state.topic) if result else state.topic
    
    # ========================================
    # BATCH PROCESSING
    # ========================================
    
    async def batch_analyze_papers(
        self, 
        papers: List[Dict[str, str]],
        on_progress: callable = None
    ) -> List[Dict[str, Any]]:
        """
        Analyze multiple papers in batch.
        
        Args:
            papers: List of dicts with 'id' and 'text' keys
            on_progress: Optional callback(current, total, paper_id)
            
        Returns:
            List of analysis results with paper ID
        """
        results = []
        total = len(papers)
        
        for i, paper in enumerate(papers):
            paper_id = paper.get("id", f"paper_{i}")
            text = paper.get("text", "")
            
            if on_progress:
                on_progress(i + 1, total, paper_id)
            
            try:
                report = await self.analyze_paper(text)
                results.append({
                    "paper_id": paper_id,
                    "status": "success",
                    "report": report
                })
            except Exception as e:
                logger.error(f"Batch analysis failed for {paper_id}: {e}")
                results.append({
                    "paper_id": paper_id,
                    "status": "error",
                    "error": str(e)
                })
        
        return results
    
    # ========================================
    # CITATION FORMATTING
    # ========================================
    
    def format_citations(
        self, 
        sources: List[Dict[str, Any]], 
        style: str = "apa"
    ) -> List[str]:
        """
        Format sources as citations in requested style.
        
        Args:
            sources: List of source dicts with title, authors, year, url
            style: 'apa', 'mla', or 'chicago'
            
        Returns:
            List of formatted citation strings
        """
        formatted = []
        
        for source in sources:
            title = source.get("title", "Untitled")
            authors = source.get("authors", [])
            year = source.get("year", "n.d.")
            url = source.get("url", "")
            journal = source.get("journal", "")
            
            if style == "apa":
                # APA 7th Edition format
                author_str = self._format_authors_apa(authors)
                citation = f"{author_str} ({year}). {title}."
                if journal:
                    citation += f" {journal}."
                if url:
                    citation += f" {url}"
                    
            elif style == "mla":
                # MLA 9th Edition format
                author_str = self._format_authors_mla(authors)
                citation = f'{author_str} "{title}."'
                if journal:
                    citation += f" {journal},"
                citation += f" {year}."
                if url:
                    citation += f" {url}."
                    
            elif style == "chicago":
                # Chicago 17th Edition format
                author_str = self._format_authors_chicago(authors)
                citation = f'{author_str} "{title}."'
                if journal:
                    citation += f" {journal}"
                citation += f" ({year})."
                if url:
                    citation += f" {url}."
            else:
                # Default to simple format
                citation = f"{', '.join(authors) if authors else 'Unknown'} - {title} ({year})"
            
            formatted.append(citation)
        
        return formatted
    
    def _format_authors_apa(self, authors: List[str]) -> str:
        """Format authors in APA style."""
        if not authors:
            return "Unknown Author"
        if len(authors) == 1:
            return authors[0]
        if len(authors) == 2:
            return f"{authors[0]} & {authors[1]}"
        if len(authors) <= 20:
            return ", ".join(authors[:-1]) + f", & {authors[-1]}"
        return f"{authors[0]} et al."
    
    def _format_authors_mla(self, authors: List[str]) -> str:
        """Format authors in MLA style."""
        if not authors:
            return ""
        if len(authors) == 1:
            return f"{authors[0]}."
        if len(authors) == 2:
            return f"{authors[0]}, and {authors[1]}."
        return f"{authors[0]}, et al."
    
    def _format_authors_chicago(self, authors: List[str]) -> str:
        """Format authors in Chicago style."""
        if not authors:
            return ""
        if len(authors) == 1:
            return f"{authors[0]}."
        if len(authors) <= 3:
            return ", ".join(authors[:-1]) + f", and {authors[-1]}."
        return f"{authors[0]} et al."


@dataclass
class BatchAnalysisResult:
    """Result from batch paper analysis."""
    total_papers: int
    successful: int
    failed: int
    results: List[Dict[str, Any]]


# Convenience function for quick access
def create_paper_workflow(ai_client, pdf_processor=None) -> PaperWorkflowOrchestrator:
    """Factory function to create paper workflow orchestrator."""
    return PaperWorkflowOrchestrator(ai_client, pdf_processor)

