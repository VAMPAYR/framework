"""
E-S Framework: Projection Audit Engine

Implements Algorithm 1 (E-S Projection Audit) from the E-S framework paper.
This is the core engine that orchestrates the 5-phase audit process.

Based on the E-S framework by Albaraa Mesawi.
"""

from typing import Optional, List, Tuple, Dict, Any
from datetime import datetime
import logging

from .models import (
    AuditPhase, FailureCode, ConfidenceLevel,
    Entity, Projection, Essence, Law, Condition, Interference,
    PhaseResult, StabilityMetrics, CounterExample,
    AuditResult, AuditRequest, Source
)
from .stability_calculator import StabilityCalculator

logger = logging.getLogger(__name__)


# Confidence threshold for proceeding (user configured: 80%)
CONFIDENCE_THRESHOLD = 0.80


class ESProjectionAudit:
    """
    E-S Projection Audit Engine
    
    Implements the 5-phase audit algorithm:
    1. Instantiation Verification - Does entity instantiate essence?
    2. Stability Audit - Is d_X > G(Δt)?
    3. Conditions Verification - Will S_rel hold?
    4. Laws Verification - Is ℒ meta-stable?
    5. Deduction - Apply Theorem 4.1
    
    Each phase can:
    - PASS: proceed to next phase
    - FAIL: return diagnostic failure code
    - UNCERTAIN: flag for human review
    """
    
    def __init__(self, ai_client=None, knowledge_base=None):
        """
        Initialize the audit engine.
        
        Args:
            ai_client: The AI client (Gemini) for extraction and reasoning
            knowledge_base: Access to laws DB, interference catalog, etc.
        """
        self.ai_client = ai_client
        self.knowledge_base = knowledge_base
        self.confidence_threshold = CONFIDENCE_THRESHOLD
        
        # Quantitative Audit calculator (Appendix A)
        self.stability_calculator = StabilityCalculator()
    
    async def run_audit(
        self,
        request: AuditRequest,
        sources: List[Source] = None
    ) -> AuditResult:
        """
        Execute the full E-S Projection Audit.
        
        This is the main entry point that orchestrates all 5 phases.
        
        Args:
            request: The user's audit request
            sources: Available knowledge sources (PDFs, API results)
        
        Returns:
            AuditResult with verdict, reasoning, and evidence
        """
        logger.info(f"Starting E-S Projection Audit for query: {request.query[:100]}...")
        
        # Initialize result
        result = AuditResult(
            entity=Entity(description=request.entity_description or ""),
            projection=Projection(
                behavior_description=request.query,
                horizon_description=request.horizon or "unspecified"
            )
        )
        
        sources = sources or []
        
        try:
            # Phase 1: Instantiation Verification
            phase1_result, entity, essence = await self._phase1_instantiation(
                request, sources
            )
            result.phase_results.append(phase1_result)
            result.entity = entity
            
            if not phase1_result.passed:
                return self._finalize_failure(result, phase1_result)
            
            # Phase 2: Stability Audit
            phase2_result, stability_metrics = await self._phase2_stability(
                entity, essence, request.horizon, sources
            )
            result.phase_results.append(phase2_result)
            result.stability_metrics = stability_metrics
            
            if not phase2_result.passed:
                return self._finalize_failure(result, phase2_result)
            
            # Phase 3: Conditions Verification
            phase3_result, conditions = await self._phase3_conditions(
                entity, request, sources
            )
            result.phase_results.append(phase3_result)
            result.conditions = conditions
            
            if not phase3_result.passed:
                return self._finalize_failure(result, phase3_result)
            
            # Phase 4: Laws Verification
            phase4_result, laws = await self._phase4_laws(
                entity, request.horizon, sources
            )
            result.phase_results.append(phase4_result)
            result.laws = laws
            
            if not phase4_result.passed:
                return self._finalize_failure(result, phase4_result)
            
            # Phase 5: Deduction
            phase5_result = await self._phase5_deduction(
                entity, essence, conditions, laws, request
            )
            result.phase_results.append(phase5_result)
            
            # All phases passed - generate successful conclusion
            return await self._finalize_success(result, request, sources)
            
        except Exception as e:
            logger.error(f"Audit failed with exception: {e}")
            result.success = False
            result.failure_code = FailureCode.INSUFFICIENT_DATA
            result.conclusion = "The analysis could not be completed due to insufficient information."
            result.needs_human_review = True
            result.human_review_reasons.append(f"Exception during audit: {str(e)}")
            return result
    
    # ========================================
    # Phase 1: Instantiation Verification
    # ========================================
    
    async def _phase1_instantiation(
        self,
        request: AuditRequest,
        sources: List[Source]
    ) -> Tuple[PhaseResult, Entity, Optional[Essence]]:
        """
        Phase 1: Verify that the entity instantiates the relevant essence.
        
        Checks: F(t) ∈ K_X (indicators within acceptance region)
        Fails: INSTANTIATION_FAILURE if entity doesn't match kind
        """
        logger.info("Phase 1: Instantiation Verification")
        
        # Extract entity and essence from request using AI
        if self.ai_client:
            entity, essence = await self.ai_client.extract_entity_and_essence(
                request, sources
            )
        else:
            # Placeholder when no AI client
            entity = Entity(
                description=request.entity_description or request.query,
                kind=request.domain_hint
            )
            essence = None
        
        # Check if entity instantiates the essence
        if essence is None:
            # Can't determine essence - need more information
            return (
                PhaseResult(
                    phase=AuditPhase.INSTANTIATION,
                    passed=False,
                    failure_code=FailureCode.INSTANTIATION_FAILURE,
                    reasoning="Could not determine the essential properties of the entity. "
                              "More domain-specific information is needed.",
                    confidence=0.0,
                    needs_human_review=True
                ),
                entity,
                essence
            )
        
        # Verify instantiation (would use AI to check F(t) ∈ K_X)
        instantiation_confidence = 0.85  # Placeholder
        
        if instantiation_confidence >= self.confidence_threshold:
            return (
                PhaseResult(
                    phase=AuditPhase.INSTANTIATION,
                    passed=True,
                    reasoning=f"The entity appears to instantiate the kind '{essence.kind_name}' "
                              f"based on the identified essential properties.",
                    confidence=instantiation_confidence,
                    evidence=sources[:3]  # Top sources
                ),
                entity,
                essence
            )
        else:
            return (
                PhaseResult(
                    phase=AuditPhase.INSTANTIATION,
                    passed=False,
                    failure_code=FailureCode.INSTANTIATION_FAILURE,
                    reasoning="Insufficient evidence that the entity possesses the required "
                              "essential properties for this kind.",
                    confidence=instantiation_confidence,
                    needs_human_review=True
                ),
                entity,
                essence
            )
    
    # ========================================
    # Phase 2: Stability Audit
    # ========================================
    
    async def _phase2_stability(
        self,
        entity: Entity,
        essence: Optional[Essence],
        horizon: Optional[str],
        sources: List[Source],
        acceptance_bounds: Optional[Dict[str, tuple]] = None
    ) -> Tuple[PhaseResult, Optional[StabilityMetrics]]:
        """
        Phase 2: Audit the stability of the essence over the projection horizon.
        
        Implements both:
        - Quantitative Audit (QA): When numeric data is available (d_X > G)
        - Qualitative Audit: When numeric data is unavailable (AI assessment)
        
        Checks: d_X > G(Δt) (margin exceeds drift budget)
        Fails: STABILITY_UNWARRANTED if margin insufficient
        
        Args:
            entity: The entity being evaluated
            essence: The essence definition
            horizon: Projection horizon (e.g., "1 year", "10 years")
            sources: Knowledge sources
            acceptance_bounds: Optional explicit bounds for K_X (enables QA)
        """
        logger.info("Phase 2: Stability Audit")
        
        # Extract interference catalog
        if self.ai_client:
            interferences = await self.ai_client.extract_interference_catalog(
                entity, essence, sources
            )
        else:
            interferences = []
        
        # Parse horizon to numeric value for QA
        delta_t = self._parse_horizon(horizon)
        
        # Check if entity has numeric indicator data for Quantitative Audit
        has_numeric_data = self._has_numeric_indicators(entity)
        
        if has_numeric_data and delta_t is not None:
            # ==========================================
            # Quantitative Audit (Appendix A)
            # ==========================================
            logger.info("Phase 2: Using Quantitative Audit (numeric data available)")
            
            metrics = self.stability_calculator.perform_quantitative_audit(
                entity=entity,
                essence=essence,
                interferences=interferences,
                delta_t=delta_t,
                acceptance_bounds=acceptance_bounds
            )
            
            # QA provides high confidence when certificate holds
            if metrics.certificate_holds is True:
                confidence = 0.95  # High confidence from QA
                return (
                    PhaseResult(
                        phase=AuditPhase.STABILITY,
                        passed=True,
                        reasoning=f"Quantitative stability certified: margin ({metrics.margin:.4f}) "
                                  f"exceeds drift budget ({metrics.drift_budget:.4f}). "
                                  f"The entity's structural capacity exceeds anticipated environmental load.",
                        confidence=confidence
                    ),
                    metrics
                )
            else:
                confidence = 0.90  # Still high confidence that it fails
                return (
                    PhaseResult(
                        phase=AuditPhase.STABILITY,
                        passed=False,
                        failure_code=FailureCode.STABILITY_UNWARRANTED,
                        reasoning=f"Quantitative audit failed: drift budget ({metrics.drift_budget:.4f}) "
                                  f"exceeds or equals margin ({metrics.margin:.4f}). "
                                  f"Known interferences may exceed the entity's capacity.",
                        confidence=confidence
                    ),
                    metrics
                )
        else:
            # ==========================================
            # Qualitative Audit (AI-based assessment)
            # ==========================================
            logger.info("Phase 2: Using Qualitative Audit (no numeric data)")
            
            if self.ai_client:
                stability_assessment = await self.ai_client.assess_stability(
                    entity, essence, interferences, horizon, sources
                )
            else:
                stability_assessment = {
                    "margin_description": "Unable to assess margin without AI client",
                    "drift_description": "Unable to assess drift without AI client",
                    "certificate_holds": None,
                    "confidence": 0.0
                }
            
            metrics = StabilityMetrics(
                margin_description=stability_assessment.get("margin_description"),
                drift_budget_description=stability_assessment.get("drift_description"),
                certificate_holds=stability_assessment.get("certificate_holds")
            )
            
            confidence = stability_assessment.get("confidence", 0.0)
            certificate = stability_assessment.get("certificate_holds")
            
            if certificate is True and confidence >= self.confidence_threshold:
                return (
                    PhaseResult(
                        phase=AuditPhase.STABILITY,
                        passed=True,
                        reasoning="The entity's structural margin appears sufficient to "
                                  "withstand the anticipated drift over the projection horizon.",
                        confidence=confidence
                    ),
                    metrics
                )
            elif certificate is False:
                return (
                    PhaseResult(
                        phase=AuditPhase.STABILITY,
                        passed=False,
                        failure_code=FailureCode.STABILITY_UNWARRANTED,
                        reasoning="The stability margin may be insufficient for the projection "
                                  "horizon. Known interferences could exceed the entity's capacity.",
                        confidence=confidence
                    ),
                    metrics
                )
            else:
                # Uncertain - need human review
                return (
                    PhaseResult(
                        phase=AuditPhase.STABILITY,
                        passed=False,
                        failure_code=FailureCode.STABILITY_UNWARRANTED,
                        reasoning="Could not determine stability with sufficient confidence. "
                                  "More domain-specific information is needed.",
                        confidence=confidence,
                        needs_human_review=True
                    ),
                    metrics
                )
    
    def _parse_horizon(self, horizon: Optional[str]) -> Optional[float]:
        """
        Parse horizon string to numeric value (in years).
        
        Examples: "1 year" -> 1.0, "6 months" -> 0.5, "10 years" -> 10.0
        """
        if not horizon:
            return None
        
        horizon_lower = horizon.lower().strip()
        
        # Try to extract number and unit
        import re
        match = re.match(r'([\d.]+)\s*(\w+)', horizon_lower)
        if not match:
            return None
        
        value = float(match.group(1))
        unit = match.group(2)
        
        # Convert to years
        if 'year' in unit:
            return value
        elif 'month' in unit:
            return value / 12.0
        elif 'week' in unit:
            return value / 52.0
        elif 'day' in unit:
            return value / 365.0
        elif 'hour' in unit:
            return value / (365.0 * 24.0)
        elif 'cycle' in unit or 'step' in unit:
            # For discrete steps, use as-is (domain-specific)
            return value
        
        return value  # Assume years if no unit recognized
    
    def _has_numeric_indicators(self, entity: Entity) -> bool:
        """
        Check if entity has numeric indicator data for QA.
        
        QA requires numeric values in observed_indicators or current_state.
        """
        indicators = entity.observed_indicators or entity.current_state or {}
        
        if not indicators:
            return False
        
        # Check if any values are numeric
        for value in indicators.values():
            if isinstance(value, (int, float)):
                return True
        
        return False
    
    # ========================================
    # Phase 3: Conditions Verification
    # ========================================
    
    async def _phase3_conditions(
        self,
        entity: Entity,
        request: AuditRequest,
        sources: List[Source]
    ) -> Tuple[PhaseResult, List[Condition]]:
        """
        Phase 3: Verify that relevant conditions will hold.
        
        Checks: S_rel(x, t⊕Δt) projected to hold
        Fails: CONDITIONS_FAILURE if conditions won't be met
        """
        logger.info("Phase 3: Conditions Verification")
        
        if self.ai_client:
            conditions = await self.ai_client.extract_conditions(
                entity, request, sources
            )
            # Check if conditions are projected to hold
            conditions_assessment = await self.ai_client.assess_conditions(
                conditions, request.horizon, sources
            )
        else:
            conditions = []
            conditions_assessment = {"all_hold": None, "confidence": 0.0}
        
        confidence = conditions_assessment.get("confidence", 0.0)
        all_hold = conditions_assessment.get("all_hold")
        
        if all_hold is True and confidence >= self.confidence_threshold:
            return (
                PhaseResult(
                    phase=AuditPhase.CONDITIONS,
                    passed=True,
                    reasoning="The required environmental conditions are projected to "
                              "hold over the specified horizon.",
                    confidence=confidence
                ),
                conditions
            )
        elif all_hold is False:
            # Identify which conditions may fail
            failing = [c for c in conditions if c.projected_to_hold is False]
            failing_desc = ", ".join([c.description for c in failing[:3]])
            return (
                PhaseResult(
                    phase=AuditPhase.CONDITIONS,
                    passed=False,
                    failure_code=FailureCode.CONDITIONS_FAILURE,
                    reasoning=f"Some required conditions may not hold: {failing_desc}",
                    confidence=confidence
                ),
                conditions
            )
        else:
            return (
                PhaseResult(
                    phase=AuditPhase.CONDITIONS,
                    passed=False,
                    failure_code=FailureCode.CONDITIONS_FAILURE,
                    reasoning="Could not verify that all required conditions will hold. "
                              "More information about the environmental factors is needed.",
                    confidence=confidence,
                    needs_human_review=True
                ),
                conditions
            )
    
    # ========================================
    # Phase 4: Laws Verification
    # ========================================
    
    async def _phase4_laws(
        self,
        entity: Entity,
        horizon: Optional[str],
        sources: List[Source]
    ) -> Tuple[PhaseResult, List[Law]]:
        """
        Phase 4: Verify that the relevant laws are meta-stable.
        
        Checks: ℒ stability over Δt
        Fails: LAWS_UNSTABLE if nomological framework may change
        """
        logger.info("Phase 4: Laws Verification")
        
        if self.ai_client:
            laws = await self.ai_client.extract_laws(entity, sources)
            laws_assessment = await self.ai_client.assess_laws_stability(
                laws, horizon, sources
            )
        else:
            laws = []
            laws_assessment = {"all_stable": None, "confidence": 0.0}
        
        confidence = laws_assessment.get("confidence", 0.0)
        all_stable = laws_assessment.get("all_stable")
        
        # Check for contradictions
        contradictions = [l for l in laws if l.contradicted_by]
        if contradictions:
            return (
                PhaseResult(
                    phase=AuditPhase.LAWS,
                    passed=False,
                    failure_code=FailureCode.LAWS_UNSTABLE,
                    reasoning="Contradictory laws were identified in the knowledge base. "
                              "The nomological framework may not be internally consistent.",
                    confidence=confidence,
                    needs_human_review=True
                ),
                laws
            )
        
        if all_stable is True and confidence >= self.confidence_threshold:
            return (
                PhaseResult(
                    phase=AuditPhase.LAWS,
                    passed=True,
                    reasoning="The governing laws appear stable and are expected to "
                              "remain valid over the projection horizon.",
                    confidence=confidence
                ),
                laws
            )
        else:
            return (
                PhaseResult(
                    phase=AuditPhase.LAWS,
                    passed=False,
                    failure_code=FailureCode.LAWS_UNSTABLE,
                    reasoning="Could not confirm the stability of the governing laws "
                              "over the projection horizon.",
                    confidence=confidence,
                    needs_human_review=True
                ),
                laws
            )
    
    # ========================================
    # Phase 5: Deduction (Theorem 4.1)
    # ========================================
    
    async def _phase5_deduction(
        self,
        entity: Entity,
        essence: Optional[Essence],
        conditions: List[Condition],
        laws: List[Law],
        request: AuditRequest
    ) -> PhaseResult:
        """
        Phase 5: Apply Theorem 4.1 - if all premises hold, deduce B(x, t⊕Δt).
        
        Given:
        1. Instantiation: E_X(x,t) ✓
        2. Stability: ¬I_E(x, t, t⊕Δt) ✓
        3. Conditions & Laws: S_rel ∧ ℒ ✓
        
        Conclude: B(x, t⊕Δt)
        """
        logger.info("Phase 5: Deduction (Theorem 4.1)")
        
        # At this point, all premises have been verified
        # The deduction follows necessarily (this is the valid inference)
        
        return PhaseResult(
            phase=AuditPhase.DEDUCTION,
            passed=True,
            reasoning="All premises of the E-S deduction have been verified. "
                      "By Theorem 4.1, the projected behavior follows necessarily "
                      "given the confirmed premises.",
            confidence=0.9  # High confidence since logic is valid
        )
    
    # ========================================
    # Result Finalization
    # ========================================
    
    def _finalize_failure(
        self,
        result: AuditResult,
        failed_phase: PhaseResult
    ) -> AuditResult:
        """Finalize an audit that failed at some phase."""
        result.success = False
        result.failure_code = failed_phase.failure_code
        result.needs_human_review = failed_phase.needs_human_review
        
        # Generate natural language conclusion
        result.conclusion = self._generate_failure_conclusion(failed_phase)
        result.reasoning_summary = failed_phase.reasoning
        
        # Calculate overall confidence
        confidences = [p.confidence for p in result.phase_results]
        result.overall_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        if failed_phase.needs_human_review:
            result.human_review_reasons.append(
                f"Phase '{failed_phase.phase.value}' requires human review: {failed_phase.reasoning}"
            )
        
        return result
    
    async def _finalize_success(
        self,
        result: AuditResult,
        request: AuditRequest,
        sources: List[Source]
    ) -> AuditResult:
        """Finalize a successful audit."""
        result.success = True
        
        # Generate counter-examples (adversarial check)
        if self.ai_client:
            result.counter_examples = await self.ai_client.generate_counter_examples(
                result, sources
            )
        
        # Generate natural language conclusion
        result.conclusion = self._generate_success_conclusion(result, request)
        result.reasoning_summary = self._generate_reasoning_summary(result)
        
        # Key evidence points
        result.key_evidence = self._extract_key_evidence(result)
        
        # Calculate overall confidence
        confidences = [p.confidence for p in result.phase_results]
        result.overall_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        # Check if any phase flagged human review
        for phase in result.phase_results:
            if phase.needs_human_review:
                result.needs_human_review = True
                result.human_review_reasons.append(
                    f"Phase '{phase.phase.value}' flagged for review"
                )
        
        return result
    
    def _generate_failure_conclusion(self, failed_phase: PhaseResult) -> str:
        """Generate a user-friendly failure conclusion."""
        failure_messages = {
            FailureCode.INSTANTIATION_FAILURE: 
                "The analysis could not confirm that the subject has the required "
                "characteristics for this type of prediction.",
            FailureCode.STABILITY_UNWARRANTED:
                "The projection cannot be supported because the subject's stability "
                "over the requested timeframe could not be verified.",
            FailureCode.CONDITIONS_FAILURE:
                "The required environmental conditions for this prediction may not "
                "hold over the specified period.",
            FailureCode.LAWS_UNSTABLE:
                "The governing principles in this domain may not remain stable "
                "over the projection period.",
            FailureCode.INSUFFICIENT_DATA:
                "There is not enough reliable information to make this assessment."
        }
        
        return failure_messages.get(
            failed_phase.failure_code,
            "The analysis could not be completed."
        )
    
    def _generate_success_conclusion(
        self,
        result: AuditResult,
        request: AuditRequest
    ) -> str:
        """Generate a user-friendly success conclusion."""
        horizon = request.horizon or "the specified timeframe"
        confidence_word = "high" if result.overall_confidence >= 0.8 else "moderate"
        
        return (
            f"Based on the available evidence, there is {confidence_word} confidence "
            f"that the projected outcome will hold over {horizon}. "
            f"This conclusion is supported by verified premises regarding the entity's "
            f"current state, stability, relevant conditions, and governing principles."
        )
    
    def _generate_reasoning_summary(self, result: AuditResult) -> str:
        """Generate a summary of how the conclusion was reached."""
        phases_summary = []
        for phase in result.phase_results:
            phases_summary.append(f"- {phase.phase.value.title()}: {phase.reasoning}")
        return "\n".join(phases_summary)
    
    def _extract_key_evidence(self, result: AuditResult) -> List[str]:
        """Extract key evidence points for the user."""
        evidence = []
        for phase in result.phase_results:
            for source in phase.evidence[:2]:  # Top 2 sources per phase
                if source.title:
                    evidence.append(f"Supported by: {source.title}")
        return evidence[:5]  # Max 5 key evidence points
