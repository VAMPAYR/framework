"""
Paper Analyzer Module - E-S Framework Implementation

Comprehensive analyzer for academic papers that identifies:
- Claims and their evidence support
- Premises (explicit, hidden, theoretical, methodological)
- Research gaps and limitations
- Methodology assessment

All output uses plain language - NO academic jargon.
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class PremiseType(str, Enum):
    """Types of premises that can be found in academic papers."""
    EXPLICIT = "explicit"           # Directly stated assumptions
    HIDDEN = "hidden"               # Implied but unstated
    THEORETICAL = "theoretical"     # Based on underlying theories
    EMPIRICAL = "empirical"         # Assumed facts from prior research
    METHODOLOGICAL = "methodological"  # Research approach assumptions
    CONCEPTUAL = "conceptual"       # Definitions taken for granted


class GapSeverity(str, Enum):
    """Severity levels for research gaps."""
    CRITICAL = "critical"       # Fundamentally undermines the work
    SIGNIFICANT = "significant" # Important limitation
    MINOR = "minor"            # Worth noting but not critical


@dataclass
class Premise:
    """A premise identified in a paper."""
    content: str
    premise_type: PremiseType
    is_justified: bool = False
    justification_source: Optional[str] = None
    concerns: List[str] = field(default_factory=list)


@dataclass
class PremiseAnalysis:
    """Complete premise analysis for a paper."""
    explicit: List[Premise] = field(default_factory=list)
    hidden: List[Premise] = field(default_factory=list)
    theoretical: List[Premise] = field(default_factory=list)
    empirical: List[Premise] = field(default_factory=list)
    methodological: List[Premise] = field(default_factory=list)
    conceptual: List[Premise] = field(default_factory=list)
    summary: str = ""
    
    @property
    def total_premises(self) -> int:
        return (len(self.explicit) + len(self.hidden) + len(self.theoretical) +
                len(self.empirical) + len(self.methodological) + len(self.conceptual))
    
    @property
    def questionable_premises(self) -> List[Premise]:
        """Get all premises with concerns."""
        all_premises = (self.explicit + self.hidden + self.theoretical + 
                       self.empirical + self.methodological + self.conceptual)
        return [p for p in all_premises if p.concerns]


@dataclass
class ResearchGap:
    """A gap identified in the research."""
    area: str
    description: str
    severity: GapSeverity
    research_question: str
    how_to_address: str


@dataclass
class Claim:
    """A claim extracted from a paper."""
    statement: str
    evidence_provided: str
    evidence_quality: str  # "strong", "moderate", "weak", "none"
    is_overstated: bool
    scope_concerns: Optional[str] = None
    citations_needed: bool = False


@dataclass
class MethodologyAssessment:
    """Assessment of research methodology."""
    design_type: str
    strengths: List[str]
    weaknesses: List[str]
    sample_adequacy: str
    controls_present: bool
    reproducibility: str  # "high", "medium", "low", "unclear"
    overall_rigor: str    # "rigorous", "adequate", "concerning", "weak"


@dataclass
class PaperAnalysisResult:
    """Complete analysis result for a paper."""
    premises: PremiseAnalysis
    gaps: List[ResearchGap]
    claims: List[Claim]
    methodology: Optional[MethodologyAssessment]
    overall_assessment: str
    key_strengths: List[str]
    key_concerns: List[str]
    recommendations: List[str]


# Enhanced prompts for paper analysis
PREMISE_ANALYSIS_PROMPT = """Analyze this academic text and identify ALL premises (assumptions).

TEXT TO ANALYZE:
{text}

Identify premises in these categories:

1. EXPLICIT PREMISES - Assumptions directly stated by the author
2. HIDDEN PREMISES - Assumptions implied but never stated  
3. THEORETICAL PREMISES - Underlying theories/frameworks assumed to be valid
4. EMPIRICAL PREMISES - Facts from prior research taken as given
5. METHODOLOGICAL PREMISES - Assumptions about the research approach being valid
6. CONCEPTUAL PREMISES - Definitions and terms taken for granted

For each premise, assess:
- Is it justified in the text? (with citation or argument)
- Are there concerns about this premise?

Return as JSON:
{{
    "explicit": [
        {{"content": "the assumption", "is_justified": true/false, "justification_source": "citation or null", "concerns": ["list of concerns or empty"]}}
    ],
    "hidden": [...same format...],
    "theoretical": [...same format...],
    "empirical": [...same format...],
    "methodological": [...same format...],
    "conceptual": [...same format...],
    "summary": "Brief overall assessment of the premises"
}}

Be thorough - papers often have many hidden assumptions. Use plain language."""


GAP_ANALYSIS_PROMPT = """Analyze this academic text and identify research gaps and limitations.

TEXT TO ANALYZE:
{text}

IMPORTANT CONTEXT:
- First determine if this is a THESIS PROPOSAL (testing hypotheses) or COMPLETED STUDY (reporting results)
- For thesis proposals: many "gaps" are actually FUTURE WORK that the study itself will address
- Standard methodological tradeoffs (cross-sectional design, regional sample) are NOT critical flaws

Types of gaps to identify:

1. METHODOLOGY GAPS - Actual flaws in research design (not standard acknowledged limitations)
2. SAMPLE GAPS - Issues not acknowledged by the author  
3. LITERATURE GAPS - Missing citations to essential prior work
4. THEORETICAL GAPS - Theory not adequately justified
5. REPLICATION GAPS - Major barriers to reproduction
6. GENERALIZABILITY GAPS - Overclaiming beyond data scope
7. MEASUREMENT GAPS - Serious issues with validity (not just "alternatives exist")
8. UNEXPLORED AREAS - Critical omissions

SEVERITY GUIDELINES:
- "critical" = Fundamentally undermines the validity of the work
- "significant" = Important limitation that readers should consider  
- "minor" = Worth noting; standard research limitation acknowledged by author

DO NOT mark as gaps:
- Cross-sectional design when author acknowledges causality limits
- Regional samples when generalizability claims are appropriately scoped
- Use of validated proxy measures with theoretical justification
- Standard thesis structure decisions

Return as JSON:
{{
    "document_type": "thesis_proposal" / "completed_study" / "other",
    "gaps": [
        {{
            "area": "Type of gap",
            "description": "What is missing or problematic",
            "severity": "critical/significant/minor",
            "is_acknowledged": true/false,
            "research_question": "Question that would address this gap",
            "how_to_address": "How future research could fix this"
        }}
    ]
}}

Be fair - distinguish between actual problems and standard research tradeoffs."""


CLAIM_ANALYSIS_PROMPT = """Analyze this academic text and identify different types of assertions.

TEXT TO ANALYZE:
{text}

CRITICAL DISTINCTION - Categorize assertions by type:

1. HYPOTHESES (H1, H2, etc.) - Propositions to be tested by the research
   - These are NOT meant to be proven yet - that's what the study tests
   - Evaluate whether they are well-grounded in theory, NOT whether they are "proven"
   - A hypothesis with theoretical justification is STRONG, not weak

2. THEORETICAL PROPOSITIONS - Claims grounded in established frameworks
   - If cited to established theory (SDT, JD-R, etc.), this is JUSTIFIED
   - Mapping concepts between fields (e.g., "Empowerment = Self-Organization") is a CONTRIBUTION, not a weakness

3. OPERATIONALIZATIONS - Choices about how to measure constructs
   - Using validated scales as proxies is STANDARD PRACTICE
   - Evaluate whether the justification is clear, not whether alternatives exist

4. EMPIRICAL CLAIMS - Assertions presented as established facts
   - THESE are what require evidence
   - Evaluate evidence quality only for these

For each item found:
- "type": "hypothesis" / "theoretical_proposition" / "operationalization" / "empirical_claim"
- "statement": The assertion
- "theoretical_basis": What theory/framework supports it (if any)
- "evidence_quality": For empirical claims only: "strong/moderate/weak/none"
- "is_well_grounded": true/false - Is the theoretical justification adequate?
- "concerns": Any legitimate concerns (NOT "needs more evidence" for hypotheses)

Return as JSON:
{{
    "document_type": "thesis_proposal" / "completed_study" / "review" / "other",
    "hypotheses": [
        {{
            "statement": "H1: X is associated with Y",
            "theoretical_basis": "JD-R model (Bakker & Demerouti, 2017)",
            "is_well_grounded": true,
            "concerns": []
        }}
    ],
    "theoretical_propositions": [...],
    "operationalizations": [
        {{
            "construct": "Self-Organization",
            "measured_by": "Psychological Empowerment scale",
            "justification": "Spreitzer (1995) dimensions map to Agile principles",
            "is_well_grounded": true,
            "concerns": []
        }}
    ],
    "empirical_claims": [
        {{
            "statement": "The claim",
            "evidence_provided": "Citations",
            "evidence_quality": "strong/moderate/weak",
            "is_overstated": false,
            "concerns": []
        }}
    ],
    "overall_assessment": "How well-structured is the argument overall"
}}

IMPORTANT: Do NOT criticize hypotheses for lacking empirical proof - that's what the study will provide.
Do NOT criticize operationalizations just because alternatives exist - evaluate the justification given.
Standard limitations (cross-sectional design) are NOT flaws - they are acknowledged tradeoffs."""


METHODOLOGY_PROMPT = """Assess the research methodology in this academic text.

TEXT TO ANALYZE:
{text}

Evaluate:

1. DESIGN TYPE - What kind of study is this? (experiment, survey, case study, meta-analysis, etc.)
2. STRENGTHS - What does the methodology do well?
3. WEAKNESSES - What are the methodological limitations?
4. SAMPLE - Is the sample adequate for the claims being made?
5. CONTROLS - Are appropriate controls in place?
6. REPRODUCIBILITY - Could someone replicate this?
7. OVERALL RIGOR - "rigorous", "adequate", "concerning", or "weak"

Return as JSON:
{{
    "design_type": "Type of research design",
    "strengths": ["list", "of", "strengths"],
    "weaknesses": ["list", "of", "weaknesses"],
    "sample_adequacy": "Assessment of sample",
    "controls_present": true/false,
    "reproducibility": "high/medium/low/unclear",
    "overall_rigor": "rigorous/adequate/concerning/weak",
    "explanation": "Brief explanation of the assessment"
}}

Be balanced - note both strengths and weaknesses."""


class PaperAnalyzer:
    """
    Comprehensive analyzer for academic papers.
    
    Performs deep analysis of:
    - Premises (explicit, hidden, theoretical, etc.)
    - Research gaps and limitations
    - Claims and evidence quality
    - Methodology assessment
    """
    
    def __init__(self, ai_client):
        """
        Initialize the paper analyzer.
        
        Args:
            ai_client: The AI client (GeminiClient) for generating analysis
        """
        self.ai = ai_client
    
    async def analyze_paper(self, paper_text: str) -> PaperAnalysisResult:
        """
        Run comprehensive analysis on an academic paper.
        
        Args:
            paper_text: The full text of the paper to analyze
            
        Returns:
            PaperAnalysisResult with all analysis components
        """
        if not self.ai or not self.ai.is_available:
            return self._empty_result("AI client not available")
        
        # Run all analyses
        premises = await self.extract_premises(paper_text)
        gaps = await self.identify_gaps(paper_text)
        claims = await self.analyze_claims(paper_text)
        methodology = await self.assess_methodology(paper_text)
        
        # Synthesize overall assessment
        overall = await self._synthesize_assessment(premises, gaps, claims, methodology)
        
        return PaperAnalysisResult(
            premises=premises,
            gaps=gaps,
            claims=claims,
            methodology=methodology,
            overall_assessment=overall.get("assessment", ""),
            key_strengths=overall.get("strengths", []),
            key_concerns=overall.get("concerns", []),
            recommendations=overall.get("recommendations", [])
        )
    
    async def extract_premises(self, text: str) -> PremiseAnalysis:
        """Extract and categorize all premises in the text."""
        result = await self.ai._generate_json(
            PREMISE_ANALYSIS_PROMPT.format(text=text[:8000])  # Limit for token budget
        )
        
        if not result:
            return PremiseAnalysis(summary="Could not analyze premises")
        
        def parse_premises(items: List, ptype: PremiseType) -> List[Premise]:
            premises = []
            for item in items or []:
                premises.append(Premise(
                    content=item.get("content", ""),
                    premise_type=ptype,
                    is_justified=item.get("is_justified", False),
                    justification_source=item.get("justification_source"),
                    concerns=item.get("concerns", [])
                ))
            return premises
        
        return PremiseAnalysis(
            explicit=parse_premises(result.get("explicit", []), PremiseType.EXPLICIT),
            hidden=parse_premises(result.get("hidden", []), PremiseType.HIDDEN),
            theoretical=parse_premises(result.get("theoretical", []), PremiseType.THEORETICAL),
            empirical=parse_premises(result.get("empirical", []), PremiseType.EMPIRICAL),
            methodological=parse_premises(result.get("methodological", []), PremiseType.METHODOLOGICAL),
            conceptual=parse_premises(result.get("conceptual", []), PremiseType.CONCEPTUAL),
            summary=result.get("summary", "")
        )
    
    async def identify_gaps(self, text: str) -> List[ResearchGap]:
        """Identify research gaps in the paper."""
        result = await self.ai._generate_json(
            GAP_ANALYSIS_PROMPT.format(text=text[:8000])
        )
        
        if not result:
            return []
        
        gaps = []
        severity_map = {
            "critical": GapSeverity.CRITICAL,
            "significant": GapSeverity.SIGNIFICANT,
            "minor": GapSeverity.MINOR
        }
        
        for gap_data in result.get("gaps", []):
            gaps.append(ResearchGap(
                area=gap_data.get("area", "Unknown"),
                description=gap_data.get("description", ""),
                severity=severity_map.get(gap_data.get("severity", "minor"), GapSeverity.MINOR),
                research_question=gap_data.get("research_question", ""),
                how_to_address=gap_data.get("how_to_address", "")
            ))
        
        return gaps
    
    async def analyze_claims(self, text: str) -> List[Claim]:
        """Analyze the claims made in the paper, distinguishing hypotheses from factual claims."""
        result = await self.ai._generate_json(
            CLAIM_ANALYSIS_PROMPT.format(text=text[:8000])
        )
        
        if not result:
            return []
        
        claims = []
        
        # Process hypotheses - these should NOT be marked as "weak" for lacking proof
        for hyp in result.get("hypotheses", []):
            # Hypotheses are well-grounded if they have theoretical basis
            is_well_grounded = hyp.get("is_well_grounded", True)
            claims.append(Claim(
                statement=f"[HYPOTHESIS] {hyp.get('statement', '')}",
                evidence_provided=hyp.get("theoretical_basis", "Theoretical framework"),
                evidence_quality="strong" if is_well_grounded else "moderate",  # Hypotheses judged by theory, not proof
                is_overstated=False,  # Hypotheses can't be "overstated" - they're propositions
                scope_concerns=None,
                citations_needed=False
            ))
        
        # Process operationalizations - these are theoretical contributions
        for op in result.get("operationalizations", []):
            is_well_grounded = op.get("is_well_grounded", True)
            claims.append(Claim(
                statement=f"[OPERATIONALIZATION] {op.get('construct', '')} measured by {op.get('measured_by', '')}",
                evidence_provided=op.get("justification", ""),
                evidence_quality="strong" if is_well_grounded else "moderate",
                is_overstated=False,
                scope_concerns=None,
                citations_needed=False
            ))
        
        # Process empirical claims - these DO require evidence
        for claim_data in result.get("empirical_claims", []):
            claims.append(Claim(
                statement=claim_data.get("statement", ""),
                evidence_provided=claim_data.get("evidence_provided", ""),
                evidence_quality=claim_data.get("evidence_quality", "moderate"),
                is_overstated=claim_data.get("is_overstated", False),
                scope_concerns=claim_data.get("scope_concerns") if claim_data.get("concerns") else None,
                citations_needed=False
            ))
        
        # Fallback: handle old-style "claims" array if new format not present
        if not claims:
            for claim_data in result.get("claims", []):
                claims.append(Claim(
                    statement=claim_data.get("statement", ""),
                    evidence_provided=claim_data.get("evidence_provided", ""),
                    evidence_quality=claim_data.get("evidence_quality", "none"),
                    is_overstated=claim_data.get("is_overstated", False),
                    scope_concerns=claim_data.get("scope_concerns"),
                    citations_needed=claim_data.get("citations_needed", False)
                ))
        
        return claims
    
    async def assess_methodology(self, text: str) -> Optional[MethodologyAssessment]:
        """Assess the research methodology."""
        result = await self.ai._generate_json(
            METHODOLOGY_PROMPT.format(text=text[:8000])
        )
        
        if not result:
            return None
        
        return MethodologyAssessment(
            design_type=result.get("design_type", "Unknown"),
            strengths=result.get("strengths", []),
            weaknesses=result.get("weaknesses", []),
            sample_adequacy=result.get("sample_adequacy", "Unknown"),
            controls_present=result.get("controls_present", False),
            reproducibility=result.get("reproducibility", "unclear"),
            overall_rigor=result.get("overall_rigor", "unclear")
        )
    
    async def _synthesize_assessment(
        self,
        premises: PremiseAnalysis,
        gaps: List[ResearchGap],
        claims: List[Claim],
        methodology: Optional[MethodologyAssessment]
    ) -> Dict[str, Any]:
        """Synthesize an overall assessment from all analyses."""
        
        # Count issues
        questionable_premises = len(premises.questionable_premises)
        critical_gaps = len([g for g in gaps if g.severity == GapSeverity.CRITICAL])
        weak_claims = len([c for c in claims if c.evidence_quality in ["weak", "none"]])
        overstated_claims = len([c for c in claims if c.is_overstated])
        
        # Build assessment
        concerns = []
        strengths = []
        recommendations = []
        
        if questionable_premises > 3:
            concerns.append(f"Multiple questionable premises ({questionable_premises} identified)")
            recommendations.append("Review and justify key assumptions more thoroughly")
        
        if critical_gaps > 0:
            concerns.append(f"{critical_gaps} critical research gap(s) identified")
            recommendations.append("Address critical methodological or theoretical gaps")
        
        if weak_claims > len(claims) / 2:
            concerns.append("Many claims lack strong evidence support")
            recommendations.append("Strengthen evidence base or temper claims")
            
        if overstated_claims > 0:
            concerns.append(f"{overstated_claims} claim(s) may be overstated relative to evidence")
            recommendations.append("Ensure claims match the scope and strength of evidence")
        
        if methodology:
            if methodology.overall_rigor in ["rigorous", "adequate"]:
                strengths.append(f"Methodology is {methodology.overall_rigor}")
            else:
                concerns.append(f"Methodology rated as {methodology.overall_rigor}")
            
            strengths.extend(methodology.strengths[:3])
        
        if premises.total_premises > 0 and questionable_premises < premises.total_premises / 3:
            strengths.append("Most premises appear reasonable and justified")
        
        # Overall assessment
        if critical_gaps == 0 and weak_claims < len(claims) / 3 and methodology and methodology.overall_rigor in ["rigorous", "adequate"]:
            assessment = "This paper appears methodologically sound with well-supported claims. Some areas could be strengthened."
        elif critical_gaps > 2 or weak_claims > len(claims) / 2:
            assessment = "This paper has significant concerns that should be addressed. Key claims need stronger support and methodology gaps should be resolved."
        else:
            assessment = "This paper shows mixed quality. While some aspects are strong, there are notable areas for improvement."
        
        return {
            "assessment": assessment,
            "strengths": strengths[:5],
            "concerns": concerns[:5],
            "recommendations": recommendations[:5]
        }
    
    def _empty_result(self, message: str) -> PaperAnalysisResult:
        """Return an empty result with error message."""
        return PaperAnalysisResult(
            premises=PremiseAnalysis(summary=message),
            gaps=[],
            claims=[],
            methodology=None,
            overall_assessment=message,
            key_strengths=[],
            key_concerns=[message],
            recommendations=["Ensure AI client is properly configured"]
        )
