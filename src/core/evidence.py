"""
E-S Framework: Evidence Module

Handles evidence assessment and strength calculation.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class Evidence:
    """A piece of evidence for or against a claim."""
    source: str
    finding: str
    direction: str  # "supporting", "contradicting", "neutral"
    strength: float  # 0.0 to 1.0
    year: Optional[int] = None
    study_type: Optional[str] = None  # "RCT", "meta-analysis", "observational", etc.


def calculate_evidence_strength(
    supporting_count: int,
    contradicting_count: int,
    neutral_count: int
) -> float:
    """
    Calculate the overall strength of evidence for a claim.
    
    Returns a score from 0.0 (strongly contradicted) to 1.0 (strongly supported).
    0.5 indicates balanced/mixed evidence.
    
    Args:
        supporting_count: Number of supporting studies/sources
        contradicting_count: Number of contradicting studies/sources
        neutral_count: Number of neutral/inconclusive studies
    
    Returns:
        Float score between 0.0 and 1.0
    """
    total = supporting_count + contradicting_count + neutral_count
    
    if total == 0:
        return 0.5  # No evidence = uncertain
    
    # Weight supporting positively, contradicting negatively
    # Neutral studies contribute to uncertainty
    score = (supporting_count - contradicting_count) / total
    
    # Normalize to 0-1 range
    normalized = (score + 1) / 2
    
    return round(normalized, 2)


def assess_evidence_quality(evidence_list: List[Evidence]) -> Dict[str, Any]:
    """
    Assess the overall quality of a body of evidence.
    
    Returns assessment including:
    - Overall strength
    - Consistency
    - Potential biases
    - What would strengthen the evidence
    """
    if not evidence_list:
        return {
            "strength": 0.0,
            "consistency": "unknown",
            "verdict": "Insufficient evidence",
            "what_would_strengthen": [
                "Primary research studies",
                "Systematic reviews",
                "Meta-analyses"
            ]
        }
    
    supporting = [e for e in evidence_list if e.direction == "supporting"]
    contradicting = [e for e in evidence_list if e.direction == "contradicting"]
    neutral = [e for e in evidence_list if e.direction == "neutral"]
    
    strength = calculate_evidence_strength(
        len(supporting), len(contradicting), len(neutral)
    )
    
    # Assess consistency
    if len(contradicting) == 0 and len(supporting) > 2:
        consistency = "highly consistent"
    elif len(contradicting) <= len(supporting) // 3:
        consistency = "mostly consistent"
    elif abs(len(supporting) - len(contradicting)) <= 1:
        consistency = "mixed"
    else:
        consistency = "inconsistent"
    
    # Generate verdict in plain language
    if strength > 0.8:
        verdict = "Strong evidence supports this claim"
    elif strength > 0.6:
        verdict = "Moderate evidence supports this claim"
    elif strength > 0.4:
        verdict = "Evidence is mixed or inconclusive"
    elif strength > 0.2:
        verdict = "Some evidence contradicts this claim"
    else:
        verdict = "Strong evidence contradicts this claim"
    
    # Suggest what would strengthen
    suggestions = []
    if len(supporting) < 3:
        suggestions.append("More supporting studies")
    if not any(e.study_type == "RCT" for e in evidence_list):
        suggestions.append("Randomized controlled trials")
    if not any(e.study_type == "meta-analysis" for e in evidence_list):
        suggestions.append("Meta-analysis of existing research")
    if all(e.year and e.year < 2020 for e in evidence_list):
        suggestions.append("Recent studies (post-2020)")
    
    return {
        "strength": strength,
        "consistency": consistency,
        "verdict": verdict,
        "supporting_count": len(supporting),
        "contradicting_count": len(contradicting),
        "neutral_count": len(neutral),
        "what_would_strengthen": suggestions or ["Replication studies"]
    }


def format_evidence_summary(assessment: Dict[str, Any]) -> str:
    """
    Format evidence assessment as plain language summary.
    
    No jargon - suitable for user-facing output.
    """
    lines = []
    
    lines.append(f"**{assessment['verdict']}**")
    lines.append("")
    
    if assessment.get("supporting_count", 0) > 0:
        lines.append(f"- {assessment['supporting_count']} sources support this")
    
    if assessment.get("contradicting_count", 0) > 0:
        lines.append(f"- {assessment['contradicting_count']} sources question this")
    
    lines.append(f"- Evidence consistency: {assessment['consistency']}")
    
    if assessment.get("what_would_strengthen"):
        lines.append("")
        lines.append("**What would increase confidence:**")
        for suggestion in assessment["what_would_strengthen"][:3]:
            lines.append(f"- {suggestion}")
    
    return "\n".join(lines)
