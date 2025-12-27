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


# The universal E-S audit prompt - applies to ANY claim
ES_AUDIT_PROMPT = """Analyze this claim using structured reasoning. Work through each phase:

CLAIM: {claim}

=== PHASE 1: IDENTIFY THE SUBJECT (Perturbative Test) ===
- What is the subject of this claim?
- What are the CORE characteristics that define it?
- Ask: "If I changed X, would this thing still be what it is?" 
- The properties where the answer is "no" are the defining ones.

=== PHASE 2: CHECK THE GOVERNING PRINCIPLES (Best Explanation) ===
- What established scientific principles or theories explain this?
- Do these principles provide the BEST explanation for observed patterns?
- Have these principles been tested and confirmed across multiple contexts?
- Is there scientific consensus, or is this still debated?

=== PHASE 3: STABILITY CHECK (Severe Testing) ===
- How robust is this claim under stress?
- What has been tested that could have broken this claim but didn't?
- What HASN'T been tested that might reveal problems?
- Are there known edge cases or exceptions?

=== PHASE 4: CONDITIONS & INTERFERENCE ===
- What external factors need to hold for this claim to be valid?
- What could disrupt or change the outcome?
- Have we identified all the things that could go wrong?
- What are we assuming stays constant?

=== PHASE 5: CONCLUSION ===
Given phases 1-4:
- If all phases pass → claim is verified
- If some phases fail → identify which ones and why
- If we lack information → be honest about uncertainty

Now synthesize into JSON:
{{
    "verdict": "verified" or "partially_verified" or "needs_more_research",
    "confidence": 0-100,
    "summary": "Plain language summary of what we actually know",
    "key_points": ["specific things that ARE well-supported by evidence"],
    "uncertainties": ["specific things we're NOT sure about or haven't tested"],
    "phase_results": {{
        "subject_defined": "clear" or "unclear" or "debated",
        "principles_established": "strong consensus" or "some evidence" or "weak/debated",
        "stability_tested": "well-tested" or "limited testing" or "untested",
        "interferences_cataloged": "comprehensive" or "partial" or "incomplete"
    }},
    "reasoning": "How you reached this conclusion, citing which phases passed or failed"
}}

CRITICAL RULES:
- Use simple, everyday language a non-expert would understand
- Never use academic jargon (no "essence", "instantiation", "nomological", etc.)
- Be honest: if something hasn't been well-tested, say so
- Only claim "verified" with high confidence if there's STRONG consensus AND severe testing"""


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
    
    async def analyze(self, claim: str) -> AnalysisResult:
        """Analyze a claim using the E-S framework."""
        if not self.ai or not self.ai.is_available:
            return AnalysisResult(
                claim_type=ClaimType.UNKNOWN,
                verdict="needs_more_research",
                confidence=0,
                summary="AI client not available for analysis."
            )
        
        # Classify the claim type
        claim_type = await self._classify_claim(claim)
        
        # Run the universal E-S audit
        return await self._run_es_audit(claim, claim_type)
    
    async def _classify_claim(self, claim: str) -> ClaimType:
        """Determine what type of claim this is."""
        prompt = f"""Classify this into ONE category:

CLAIM: {claim}

Categories:
- factual: Can be verified true/false
- causal: About cause and effect
- prediction: About the future
- definition: Asking what something is

Reply with just the category name."""

        result = await self.ai._generate(prompt)
        if result:
            result = result.strip().lower()
            for ct in ClaimType:
                if ct.value in result:
                    return ct
        return ClaimType.FACTUAL
    
    async def _run_es_audit(self, claim: str, claim_type: ClaimType) -> AnalysisResult:
        """Run the full E-S audit on a claim."""
        
        # Use the universal E-S audit prompt
        result = await self.ai._generate_json(
            ES_AUDIT_PROMPT.format(claim=claim)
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
        thinking_steps = []
        
        if phase_results:
            phases = [
                ("Subject Definition", phase_results.get("subject_defined", "unclear")),
                ("Scientific Principles", phase_results.get("principles_established", "unknown")),
                ("Stability (Severe Testing)", phase_results.get("stability_tested", "untested")),
                ("Interference Catalog", phase_results.get("interferences_cataloged", "incomplete"))
            ]
            for name, status in phases:
                thinking_steps.append({
                    "title": name,
                    "content": str(status)
                })
        
        return AnalysisResult(
            claim_type=claim_type,
            verdict=result.get("verdict", "needs_more_research"),
            confidence=min(result.get("confidence", 50), 95),
            summary=result.get("summary", ""),
            key_points=result.get("key_points", []),
            uncertainties=result.get("uncertainties", []),
            thinking_process=result.get("reasoning", ""),
            thinking_steps=thinking_steps
        )
