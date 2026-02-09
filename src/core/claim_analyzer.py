"""
Claim Analyzer Module - E-S Framework Implementation

Applies the universal E-S logic to any claim:
1. Instantiation - What kind of thing are we analyzing?
2. Stability - Will it remain that kind over the projection?
3. Conditions - What external factors must hold?
4. Laws - What established principles govern this?
5. Deduction - Given premises, what follows?

All output uses plain language - NO academic jargon.
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ClaimType(Enum):
    """Types of claims that can be analyzed."""
    FACTUAL = "factual"           # "X is true"
    CAUSAL = "causal"             # "X causes Y"
    PREDICTION = "prediction"      # "X will happen"
    DEFINITION = "definition"      # "What is X"
    COMPARISON = "comparison"      # "X vs Y"
    OPEN_DEBATE = "open_debate"   # Philosophical/metaphysical - no empirical resolution
    UNKNOWN = "unknown"


@dataclass
class AnalysisResult:
    """Result of claim analysis."""
    claim_type: ClaimType
    verdict: str
    confidence: int
    summary: str
    key_points: List[str] = field(default_factory=list)
    uncertainties: List[str] = field(default_factory=list)
    thinking_process: str = ""
    thinking_steps: List[Dict[str, str]] = field(default_factory=list)
    # Enhanced response quality fields
    specific_metrics: List[str] = field(default_factory=list)
    study_quality_note: str = ""
    phase_explanations: Dict[str, str] = field(default_factory=dict)
    # New root cause fix fields
    causal_mechanism: str = ""
    context_comparison: str = ""
    why_evidence_mixed: str = ""
    sources_used: List[str] = field(default_factory=list)
    # Philosophical debate fields
    positions: List[Dict[str, Any]] = field(default_factory=list)
    big_picture: str = ""
    why_unresolved: str = ""
    recent_developments: str = ""
    key_terms: List[str] = field(default_factory=list)
    further_reading: List[str] = field(default_factory=list)


# The universal E-S audit prompt - applies to ANY claim
ES_AUDIT_PROMPT = """Analyze this claim using structured reasoning. Work through each phase:

CLAIM: {claim}

{sources_section}

=== PHASE 1: IDENTIFY THE SUBJECT ===
- What specifically is being claimed?
- What are the key measurable components? (e.g., specific biomarkers, metrics, outcomes)
- Be SPECIFIC: name exact measurements when possible (e.g., "CRP levels" not just "inflammation")

=== PHASE 2: CHECK THE GOVERNING PRINCIPLES ===
- What established scientific principles or theories explain this?
- Is there scientific consensus, or is this still debated?
- What TYPE of studies support this? (RCTs, meta-analyses, observational, etc.)
- Approximately how much research exists? (e.g., "5+ RCTs", "limited case studies")

=== PHASE 2.5: EXPLAIN THE MECHANISM (for causal claims) ===
- What is the step-by-step pathway? Structure as: A → B → C
- Example: "Saturated fat → raises LDL cholesterol → LDL deposits in arteries → atherosclerosis → CVD"
- Don't just say "X causes Y" - trace the biological/logical chain
- If the mechanism is unknown or debated, say so explicitly with what IS known

=== PHASE 3: STABILITY CHECK (Severe Testing) ===
- How robust is this claim across different populations and conditions?
- What sample sizes have been studied? (give ranges like "n=50-500")
- What HASN'T been tested that might reveal problems?
- Are there known exceptions or contradicting findings?

=== PHASE 3.5: IF EVIDENCE APPEARS MIXED ===
- Don't just say "evidence is mixed" - EXPLAIN WHY it appears mixed:
  * Different populations studied?
  * Different measurement methods or definitions?
  * Different comparison/replacement conditions? (This is critical!)
  * Publication bias or study quality differences?
- Name the specific factor causing apparent contradictions

=== PHASE 4: CONDITIONS & CONTEXT ===
- What specific factors could change the outcome?
- CONTEXT MATTERS: What is the comparison/replacement?
  * Example: "Replacing sat fat with sugar = neutral; with olive oil = protective"
- Are there different SOURCES/FORMS that behave differently?
  * Example: "Saturated fat from dairy vs processed meat may have different effects"
- What populations might respond differently?

=== PHASE 5: CONCLUSION ===
Given phases 1-4, reach a verdict and be SPECIFIC about:
- Exactly WHAT has been shown (not generalizations)
- In WHOM it has been tested  
- Under WHAT conditions and comparisons
- What remains UNKNOWN

Now synthesize into JSON:
{{
    "verdict": "verified" or "partially_verified" or "needs_more_research",
    "confidence": 0-100,
    "summary": "Plain language summary - be specific about what we actually know",
    "key_points": ["specific findings with details like sample sizes or effect magnitudes"],
    "uncertainties": ["specific unknowns relevant to THIS claim, not generic statements"],
    "causal_mechanism": "The A → B → C chain if this is a causal claim, or 'Not a causal claim' / 'Mechanism unknown'",
    "context_comparison": "What the key comparison is (e.g., 'compared to unsaturated fat replacement')",
    "why_evidence_mixed": "If evidence appears mixed, explain the underlying reason here. Leave empty if evidence is consistent.",
    "specific_metrics": ["list exact biomarkers, measurements, or outcomes mentioned (e.g., CRP, IL-6, HDRS score)"],
    "study_quality_note": "Brief description of evidence strength (e.g., '3 meta-analyses, 12 RCTs with n=50-2000')",
    "phase_explanations": {{
        "definition": "What we're measuring and why it matters - 1-2 sentences",
        "evidence": "What the research shows and how strong it is - 1-2 sentences", 
        "testing": "How well this has been tested and what gaps exist - 1-2 sentences",
        "factors": "What could affect results and what we're assuming - 1-2 sentences"
    }},
    "phase_results": {{
        "subject_defined": "clear" or "unclear" or "debated",
        "principles_established": "strong consensus" or "some evidence" or "weak/debated",
        "stability_tested": "well-tested" or "limited testing" or "untested",
        "interferences_cataloged": "comprehensive" or "partial" or "incomplete"
    }},
    "reasoning": "How you reached this conclusion, citing specific evidence",
    "sources_used": ["titles of sources you referenced, if any were provided"]
}}

CRITICAL RULES:
- Be SPECIFIC: Use actual numbers, study types, and measurement names
- For causal claims, ALWAYS trace the mechanism chain (A → B → C)
- For mixed evidence, ALWAYS explain WHY (don't just say "mixed")
- CONTEXT MATTERS: Always clarify what the comparison/replacement is
- If you don't know specific details, say "could not identify specific [X]" rather than making it up
- Use simple, everyday language a non-expert would understand
- Never use academic jargon (no "essence", "instantiation", "nomological", etc.)
- Only claim "verified" with high confidence if there's STRONG consensus AND severe testing
- If sources were provided above, cite them when relevant"""


# Prompt for philosophical debates and open questions - NOT verification
PHILOSOPHICAL_DEBATE_PROMPT = """You are explaining an open philosophical or scientific debate. This is NOT a fact-check - it's an educational survey of the current state of knowledge.

QUESTION: {claim}

{sources_section}

Your goal: Help the reader understand the debate, not render a verdict.

=== STRUCTURE YOUR RESPONSE ===

1. THE BIG PICTURE (1-2 sentences)
   - Frame why this is a major unsolved question
   - What makes it hard to answer?

2. THE MAJOR POSITIONS (survey each major view)
   For each position:
   - Name the theory/view specifically (e.g., "Global Neuronal Workspace Theory", not "some theories")
   - Explain the core idea using an ANALOGY if helpful
   - Who are key proponents? (name philosophers/scientists if known)
   - What evidence or arguments support it?
   - What are the main criticisms?

3. RECENT DEVELOPMENTS (if applicable)
   - Any recent studies, experiments, or debates?
   - Has the field shifted in any direction?

4. WHY THE DEBATE CONTINUES
   - What makes this so hard to resolve?
   - What would it take to settle the question?

=== OUTPUT AS JSON ===
{{
    "question_type": "open_debate",
    "status": "This is an unsolved/actively debated question",
    "big_picture": "1-2 sentence framing of why this matters and why it's hard",
    "positions": [
        {{
            "name": "Theory/Position Name (e.g., 'Physicalism / Emergentism')",
            "core_idea": "What this view claims, explained simply",
            "analogy": "A helpful analogy if applicable, e.g., 'Like wetness emerging from water molecules...'",
            "key_proponents": ["Named philosophers/scientists if known"],
            "supporting_arguments": ["List of arguments/evidence for this view"],
            "main_criticisms": ["List of critiques against this view"]
        }}
    ],
    "recent_developments": "Recent studies, experiments, or shifts in the field (if any)",
    "why_unresolved": "Why this debate hasn't been settled and what would be needed",
    "key_terms": ["Important concepts the reader should know"],
    "further_reading": ["Suggested topics or thinkers to explore"]
}}

CRITICAL RULES:
- NAME specific theories, thinkers, and experiments - don't be vague
- Use ANALOGIES to make abstract ideas concrete
- Present ALL major sides fairly - this is education, not advocacy
- Don't assign a confidence percentage - that's meaningless for open debates
- Be intellectually honest about what we don't know
- Write for a smart non-specialist - clear but not dumbed down"""


class ClaimAnalyzer:
    """
    Applies E-S framework logic to analyze claims.
    
    The framework phases are:
    1. Identify what we're analyzing (instantiation)
    2. Check if it's stable over time (stability audit)
    3. Check external factors (conditions)
    4. Check governing principles (laws)
    5. Draw conclusion (deduction)
    """
    
    def __init__(self, ai_client):
        self.ai = ai_client
    
    async def analyze(self, claim: str, sources: List = None) -> AnalysisResult:
        """Analyze a claim using the E-S framework.
        
        Args:
            claim: The claim to analyze
            sources: Optional list of Source objects to ground the analysis
        """
        if not self.ai or not self.ai.is_available:
            return AnalysisResult(
                claim_type=ClaimType.UNKNOWN,
                verdict="needs_more_research",
                confidence=0,
                summary="AI client not available for analysis."
            )
        
        # Classify the claim type
        claim_type = await self._classify_claim(claim)
        
        # Route to appropriate handler based on claim type
        if claim_type == ClaimType.OPEN_DEBATE:
            return await self._run_philosophical_debate(claim, sources)
        else:
            # Run the universal E-S audit with sources
            return await self._run_es_audit(claim, claim_type, sources)
    
    def _build_source_context(self, sources: List) -> str:
        """Build source context section for the prompt."""
        if not sources:
            return ""
        
        source_texts = []
        for i, source in enumerate(sources, 1):
            snippet = source.content_snippet[:300] if source.content_snippet else "No abstract available"
            authors = ", ".join(source.authors[:3]) if source.authors else "Unknown"
            if len(source.authors) > 3:
                authors += " et al."
            source_texts.append(
                f"{i}. \"{source.title}\" ({authors}, {source.year or 'n.d.'})\n"
                f"   {snippet}..."
            )
        
        return f"""=== AVAILABLE SOURCES ===
The following academic sources have been retrieved and filtered for relevance.
Use them to ground your analysis. Cite by title when you reference specific findings.

{chr(10).join(source_texts)}

"""
    
    async def _classify_claim(self, claim: str) -> ClaimType:
        """Determine what type of claim this is."""
        prompt = f"""Classify this into ONE category:

CLAIM: {claim}

Categories:
- factual: Can be verified true/false with evidence
- causal: About cause and effect relationships
- prediction: About the future
- definition: Asking what something is
- open_debate: Philosophical/metaphysical question with no empirical resolution
  Examples: consciousness, free will, meaning of life, nature of reality, 
  existence of God, foundations of ethics, hard problem of mind

IMPORTANT: If this is fundamentally a philosophical debate where reasonable 
people/experts disagree and there's no way to empirically settle it, 
classify as "open_debate".

Reply with just the category name."""

        result = await self.ai._generate(prompt)
        if result:
            result = result.strip().lower()
            for ct in ClaimType:
                if ct.value in result:
                    return ct
        return ClaimType.FACTUAL
    
    async def _run_es_audit(self, claim: str, claim_type: ClaimType, sources: List = None) -> AnalysisResult:
        """Run the full E-S audit on a claim with optional sources."""
        
        # Build source context if sources provided
        sources_section = self._build_source_context(sources) if sources else ""
        
        # Use the universal E-S audit prompt
        result = await self.ai._generate_json(
            ES_AUDIT_PROMPT.format(claim=claim, sources_section=sources_section)
        )
        
        if not result:
            return AnalysisResult(
                claim_type=claim_type,
                verdict="needs_more_research",
                confidence=30,
                summary="Could not complete analysis. The claim may require more specific information."
            )
        
        # Extract phase results for thinking steps
        phase_results = result.get("phase_results", {})
        phase_explanations = result.get("phase_explanations", {})
        
        # Build thinking steps with explanations
        thinking_steps = []
        phase_mapping = [
            ("definition", "What We're Analyzing", phase_results.get("subject_defined", "unclear")),
            ("evidence", "Scientific Evidence", phase_results.get("principles_established", "unknown")),
            ("testing", "How Well-Tested", phase_results.get("stability_tested", "untested")),
            ("factors", "Influencing Factors", phase_results.get("interferences_cataloged", "incomplete"))
        ]
        
        for key, title, status in phase_mapping:
            explanation = phase_explanations.get(key, "")
            thinking_steps.append({
                "title": title,
                "status": str(status),
                "content": explanation if explanation else f"Status: {status}"
            })
        
        return AnalysisResult(
            claim_type=claim_type,
            verdict=result.get("verdict", "needs_more_research"),
            confidence=min(result.get("confidence", 50), 95),
            summary=result.get("summary", ""),
            key_points=result.get("key_points", []),
            uncertainties=result.get("uncertainties", []),
            thinking_process=result.get("reasoning", ""),
            thinking_steps=thinking_steps,
            specific_metrics=result.get("specific_metrics", []),
            study_quality_note=result.get("study_quality_note", ""),
            phase_explanations=phase_explanations,
            # New root cause fix fields
            causal_mechanism=result.get("causal_mechanism", ""),
            context_comparison=result.get("context_comparison", ""),
            why_evidence_mixed=result.get("why_evidence_mixed", ""),
            sources_used=result.get("sources_used", [])
        )
    
    async def _run_philosophical_debate(self, claim: str, sources: List = None) -> AnalysisResult:
        """Handle philosophical/open debate questions with narrative format."""
        
        # Build source context if sources provided
        sources_section = self._build_source_context(sources) if sources else ""
        
        # Use the philosophical debate prompt
        result = await self.ai._generate_json(
            PHILOSOPHICAL_DEBATE_PROMPT.format(claim=claim, sources_section=sources_section)
        )
        
        if not result:
            return AnalysisResult(
                claim_type=ClaimType.OPEN_DEBATE,
                verdict="open_debate",
                confidence=0,  # No confidence for debates
                summary="Could not generate analysis for this philosophical question."
            )
        
        # Build summary from positions
        positions = result.get("positions", [])
        position_names = [p.get("name", "Unknown") for p in positions[:3]]
        summary = result.get("big_picture", "")
        if position_names:
            summary += f" Major positions include: {', '.join(position_names)}."
        
        # For debates, we display positions in a dedicated section, not as thinking steps
        thinking_steps = []
        
        return AnalysisResult(
            claim_type=ClaimType.OPEN_DEBATE,
            verdict="open_debate",
            confidence=0,  # Meaningless for philosophical debates
            summary=summary,
            key_points=[pos.get("core_idea", "") for pos in positions if pos.get("core_idea")],
            uncertainties=[result.get("why_unresolved", "")],
            thinking_process=result.get("why_unresolved", ""),
            thinking_steps=thinking_steps,
            # Debate-specific fields
            positions=positions,
            big_picture=result.get("big_picture", ""),
            why_unresolved=result.get("why_unresolved", ""),
            recent_developments=result.get("recent_developments", ""),
            key_terms=result.get("key_terms", []),
            further_reading=result.get("further_reading", [])
        )

