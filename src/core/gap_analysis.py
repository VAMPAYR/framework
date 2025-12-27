"""
E-S Framework: Gap Analysis Module

Identifies gaps in theories and literature using the E-S audit failures
as diagnostic signals.

Based on the E-S framework by Albaraa Mesawi.
"""

from typing import List, Dict, Any
from dataclasses import dataclass
from enum import Enum

from ..core.models import AuditResult, FailureCode, PhaseResult


class GapType(str, Enum):
    """Types of theoretical/literature gaps."""
    ESSENCE_UNDEFINED = "essence_undefined"
    LAWS_MISSING = "laws_missing"
    LAWS_CONTRADICTORY = "laws_contradictory"
    CONDITIONS_UNSPECIFIED = "conditions_unspecified"
    INTERFERENCE_CATALOG_INCOMPLETE = "interference_catalog_incomplete"
    STABILITY_METRICS_UNKNOWN = "stability_metrics_unknown"
    COUNTER_EXAMPLES_UNEXPLORED = "counter_examples_unexplored"


@dataclass
class Gap:
    """A identified gap in theory or literature."""
    gap_type: GapType
    description: str
    research_question: str
    domain: str
    severity: str  # "critical", "significant", "minor"
    suggested_sources: List[str] = None


class GapAnalyzer:
    """
    Analyzes E-S audit results to identify gaps in theory or literature.
    
    When an audit fails or has low confidence, it reveals specific gaps
    that could be addressed by future research.
    """
    
    def analyze_audit(self, result: AuditResult) -> List[Gap]:
        """
        Extract gaps from an audit result.
        
        Every audit failure or uncertainty is a signal of a knowledge gap.
        """
        gaps = []
        
        # Analyze each phase for gaps
        for phase_result in result.phase_results:
            phase_gaps = self._analyze_phase(phase_result, result)
            gaps.extend(phase_gaps)
        
        # Check for insufficient counter-examples
        if result.success and len(result.counter_examples) < 2:
            gaps.append(Gap(
                gap_type=GapType.COUNTER_EXAMPLES_UNEXPLORED,
                description="Few counter-examples identified for this projection",
                research_question="What conditions or scenarios could falsify this projection?",
                domain=result.entity.kind or "general",
                severity="minor"
            ))
        
        # Check for low overall confidence even on success
        if result.success and result.overall_confidence < 0.85:
            gaps.append(Gap(
                gap_type=GapType.LAWS_MISSING,
                description="Projection succeeded but with moderate confidence",
                research_question="What additional evidence would strengthen confidence in this projection?",
                domain=result.entity.kind or "general",
                severity="significant"
            ))
        
        return gaps
    
    def _analyze_phase(
        self,
        phase: PhaseResult,
        result: AuditResult
    ) -> List[Gap]:
        """Analyze a specific phase for gaps."""
        gaps = []
        domain = result.entity.kind or "general"
        
        # Phase failed - clear gap signal
        if not phase.passed:
            gap = self._failure_to_gap(phase, domain)
            if gap:
                gaps.append(gap)
        
        # Phase passed but with low confidence
        elif phase.confidence < 0.8:
            gap = self._low_confidence_gap(phase, domain)
            if gap:
                gaps.append(gap)
        
        # Phase needs human review
        if phase.needs_human_review:
            gaps.append(Gap(
                gap_type=GapType.LAWS_MISSING,
                description=f"Phase '{phase.phase.value}' requires expert review",
                research_question=f"What domain expertise is needed to evaluate {phase.phase.value}?",
                domain=domain,
                severity="significant"
            ))
        
        return gaps
    
    def _failure_to_gap(self, phase: PhaseResult, domain: str) -> Gap:
        """Convert a phase failure to a specific gap."""
        
        if phase.failure_code == FailureCode.INSTANTIATION_FAILURE:
            return Gap(
                gap_type=GapType.ESSENCE_UNDEFINED,
                description="Cannot determine if entity instantiates the claimed kind",
                research_question="What essential properties define this kind? How can they be measured?",
                domain=domain,
                severity="critical",
                suggested_sources=[
                    "Taxonomic literature",
                    "Definitional/conceptual papers",
                    "Measurement validation studies"
                ]
            )
        
        elif phase.failure_code == FailureCode.STABILITY_UNWARRANTED:
            return Gap(
                gap_type=GapType.STABILITY_METRICS_UNKNOWN,
                description="Cannot determine stability margin or drift budget",
                research_question="What is the structural resilience of this kind? What stresses can it withstand?",
                domain=domain,
                severity="critical",
                suggested_sources=[
                    "Longitudinal studies",
                    "Stress-testing research",
                    "Reliability/durability studies"
                ]
            )
        
        elif phase.failure_code == FailureCode.CONDITIONS_FAILURE:
            return Gap(
                gap_type=GapType.CONDITIONS_UNSPECIFIED,
                description="Required environmental conditions are unclear or may not hold",
                research_question="What extrinsic conditions are necessary for this projection? Are they realistic?",
                domain=domain,
                severity="significant",
                suggested_sources=[
                    "Contextual/environmental studies",
                    "Boundary condition research",
                    "External validity studies"
                ]
            )
        
        elif phase.failure_code == FailureCode.LAWS_UNSTABLE:
            return Gap(
                gap_type=GapType.LAWS_CONTRADICTORY,
                description="Governing laws are unclear, contradictory, or may not be stable",
                research_question="What are the fundamental laws governing this domain? Are there conflicting theories?",
                domain=domain,
                severity="critical",
                suggested_sources=[
                    "Review articles",
                    "Meta-analyses",
                    "Theoretical foundation papers"
                ]
            )
        
        elif phase.failure_code == FailureCode.INSUFFICIENT_DATA:
            return Gap(
                gap_type=GapType.LAWS_MISSING,
                description="Insufficient literature or data to support the analysis",
                research_question="What empirical studies are needed to establish evidence in this area?",
                domain=domain,
                severity="critical",
                suggested_sources=[
                    "Systematic reviews",
                    "Primary research studies",
                    "Data collection initiatives"
                ]
            )
        
        return None
    
    def _low_confidence_gap(self, phase: PhaseResult, domain: str) -> Gap:
        """Create a gap for low-confidence phases."""
        gap_types = {
            "instantiation": GapType.ESSENCE_UNDEFINED,
            "stability": GapType.STABILITY_METRICS_UNKNOWN,
            "conditions": GapType.CONDITIONS_UNSPECIFIED,
            "laws": GapType.LAWS_MISSING,
            "deduction": GapType.LAWS_MISSING
        }
        
        return Gap(
            gap_type=gap_types.get(phase.phase.value, GapType.LAWS_MISSING),
            description=f"Low confidence ({phase.confidence:.0%}) in {phase.phase.value} phase",
            research_question=f"What additional evidence would increase confidence in {phase.phase.value}?",
            domain=domain,
            severity="minor"
        )
    
    def format_gaps_report(self, gaps: List[Gap]) -> str:
        """Format gaps into a readable report."""
        if not gaps:
            return "No significant gaps identified."
        
        lines = ["## Knowledge Gaps Identified\n"]
        
        # Group by severity
        critical = [g for g in gaps if g.severity == "critical"]
        significant = [g for g in gaps if g.severity == "significant"]
        minor = [g for g in gaps if g.severity == "minor"]
        
        if critical:
            lines.append("### Critical Gaps\n")
            for gap in critical:
                lines.append(f"**{gap.gap_type.value.replace('_', ' ').title()}**")
                lines.append(f"- {gap.description}")
                lines.append(f"- Research question: *{gap.research_question}*")
                if gap.suggested_sources:
                    lines.append(f"- Suggested sources: {', '.join(gap.suggested_sources)}")
                lines.append("")
        
        if significant:
            lines.append("### Significant Gaps\n")
            for gap in significant:
                lines.append(f"**{gap.gap_type.value.replace('_', ' ').title()}**")
                lines.append(f"- {gap.description}")
                lines.append(f"- Research question: *{gap.research_question}*")
                lines.append("")
        
        if minor:
            lines.append("### Minor Gaps\n")
            for gap in minor:
                lines.append(f"- {gap.description}")
                lines.append(f"  - {gap.research_question}")
                lines.append("")
        
        return "\n".join(lines)
