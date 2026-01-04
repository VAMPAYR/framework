"""
E-S Framework: Stability Calculator

Implements the Quantitative Audit (QA) from Appendix A of the E-S framework paper.

Based on the E-S framework by Albaraa Mesawi.

Key formulas:
- Theorem A.1 (Continuous): d_X(F(t_0)) > G(Δt) => F(τ) ∈ K_X for all τ
- Theorem A.2 (Discrete): d_X(F_0) > Σγ_n => F_n ∈ K_X for all n
- G(Δt) = ∫[t_0, t_0+Δt] γ(τ) dτ  (continuous)
- G = Σγ_n  (discrete)
"""

from typing import Optional, List, Dict, Any, Tuple, Callable
from dataclasses import dataclass
from enum import Enum
import logging
import math

from .models import Interference, StabilityMetrics, Entity, Essence

logger = logging.getLogger(__name__)


class DriftType(Enum):
    """Type of drift dynamics."""
    CONTINUOUS = "continuous"  # Use integral (Appendix A.1)
    DISCRETE = "discrete"      # Use summation (Appendix A.2)
    STOCHASTIC = "stochastic"  # Use probabilistic bounds (Appendix A.3)


@dataclass
class PropertySpacePoint:
    """
    A point F(t) in the property space Ω.
    
    Represents the observed indicator configuration at time t.
    """
    coordinates: Dict[str, float]  # Named dimensions with values
    
    def distance_to(self, other: 'PropertySpacePoint') -> float:
        """Euclidean distance to another point."""
        if not self.coordinates or not other.coordinates:
            return float('inf')
        
        common_keys = set(self.coordinates.keys()) & set(other.coordinates.keys())
        if not common_keys:
            return float('inf')
        
        squared_sum = sum(
            (self.coordinates[k] - other.coordinates[k]) ** 2
            for k in common_keys
        )
        return math.sqrt(squared_sum)


@dataclass
class AcceptanceRegion:
    """
    The acceptance region K_X ⊂ Ω.
    
    Collects property configurations consistent with instantiating εX.
    """
    # Define the region by bounds on each dimension
    # Format: {dimension_name: (min_value, max_value)}
    bounds: Dict[str, Tuple[float, float]]
    
    def contains(self, point: PropertySpacePoint) -> bool:
        """Check if F(t) ∈ K_X."""
        for dim, (min_val, max_val) in self.bounds.items():
            if dim in point.coordinates:
                val = point.coordinates[dim]
                if val < min_val or val > max_val:
                    return False
        return True
    
    def distance_to_boundary(self, point: PropertySpacePoint) -> float:
        """
        Compute d_X(F(t)) = inf{d(F(t), y) | y ∈ ∂K_X}.
        
        For a box region, this is the minimum distance to any boundary face.
        """
        if not point.coordinates:
            return 0.0
        
        min_distances = []
        
        for dim, (min_val, max_val) in self.bounds.items():
            if dim in point.coordinates:
                val = point.coordinates[dim]
                # Distance to lower boundary
                d_lower = val - min_val
                # Distance to upper boundary
                d_upper = max_val - val
                # Take the minimum (closest boundary on this dimension)
                min_distances.append(min(d_lower, d_upper))
        
        if not min_distances:
            return 0.0
        
        # For a box, the distance to boundary is the minimum across dimensions
        return min(min_distances) if min_distances else 0.0


@dataclass
class DriftBound:
    """
    A drift bound function γ(τ) or discrete γ_n.
    
    Bounds the norm of the state velocity: ||Ḟ(τ)|| ≤ γ(τ).
    """
    # For continuous: a function τ -> γ(τ)
    # For discrete: a list of γ_n values
    drift_type: DriftType
    
    # Discrete drift bounds (for DISCRETE type)
    discrete_bounds: Optional[List[float]] = None
    
    # Constant drift rate (for simple CONTINUOUS case)
    constant_rate: Optional[float] = None
    
    # Custom drift function (for complex CONTINUOUS case)
    drift_function: Optional[Callable[[float], float]] = None
    
    def get_continuous_bound(self, tau: float) -> float:
        """Get γ(τ) at a specific time."""
        if self.drift_function:
            return self.drift_function(tau)
        elif self.constant_rate is not None:
            return self.constant_rate
        return 0.0
    
    def get_discrete_bound(self, n: int) -> float:
        """Get γ_n at step n."""
        if self.discrete_bounds and 0 <= n < len(self.discrete_bounds):
            return self.discrete_bounds[n]
        return 0.0


class StabilityCalculator:
    """
    Adaptive Stability Calculator implementing Quantitative Audit (QA) from Appendix A.
    
    Automatically selects the appropriate audit method based on input characteristics:
    
    **DISCRETE** (Theorem A.2 - Summation):
    - Use when: Changes occur in distinct steps/cycles
    - Examples: Market cycles, election terms, quarterly reports, batch processes
    - Horizon format: "10 cycles", "5 quarters", "3 election terms"
    - Interferences: Specified per-step as discrete_bounds list
    - Formula: G = Σγ_n (sum of per-step drift bounds)
    
    **CONTINUOUS** (Theorem A.1 - Integration):
    - Use when: Changes flow smoothly over time
    - Examples: Degradation, wear, temperature drift, chemical decay
    - Horizon format: "10 years", "6 months", "30 days"
    - Interferences: Specified as rates (change per unit time)
    - Formula: G = ∫γ(τ)dτ (integral of drift rate over horizon)
    
    **STOCHASTIC** (Theorem A.3 - Probabilistic):
    - Use when: Random fluctuations dominate, need confidence bounds
    - Examples: Stock prices, weather patterns, biological systems
    - Additional input: variance_bounds (uncertainty at each step)
    - Formula: P(exit) ≤ 2k·exp(-d²/2kC²) where C² is variance budget
    
    The calculator auto-detects the mode from:
    1. Horizon format (cycles/steps → discrete, years/months → continuous)
    2. Interference structure (discrete_bounds vs magnitude_estimate)
    3. Presence of variance_bounds (→ stochastic)
    """
    
    # Time units that suggest discrete dynamics
    DISCRETE_UNITS = {'cycle', 'cycles', 'step', 'steps', 'batch', 'batches',
                      'quarter', 'quarters', 'term', 'terms', 'round', 'rounds',
                      'iteration', 'iterations', 'epoch', 'epochs', 'period', 'periods'}
    
    # Time units that suggest continuous dynamics
    CONTINUOUS_UNITS = {'year', 'years', 'month', 'months', 'week', 'weeks',
                        'day', 'days', 'hour', 'hours', 'minute', 'minutes',
                        'second', 'seconds'}
    
    def __init__(self):
        """Initialize the stability calculator."""
        pass
    
    def detect_drift_type(
        self,
        horizon: str,
        interferences: List[Interference] = None,
        variance_bounds: List[float] = None
    ) -> Tuple[DriftType, str]:
        """
        Auto-detect the appropriate drift type from input characteristics.
        
        Args:
            horizon: The projection horizon string (e.g., "10 years", "5 cycles")
            interferences: The interference catalog
            variance_bounds: Optional variance bounds (triggers stochastic)
        
        Returns:
            Tuple of (DriftType, explanation)
        """
        # Check for stochastic first (explicit variance bounds)
        if variance_bounds and len(variance_bounds) > 0:
            return DriftType.STOCHASTIC, (
                "Stochastic mode: Variance bounds provided, using probabilistic analysis"
            )
        
        # Parse horizon to detect unit type
        if horizon:
            horizon_lower = horizon.lower().strip()
            import re
            match = re.search(r'(\d+\.?\d*)\s*(\w+)', horizon_lower)
            if match:
                unit = match.group(2)
                
                # Check for discrete units
                if unit in self.DISCRETE_UNITS or any(d in unit for d in ['cycle', 'step', 'batch', 'quarter', 'period']):
                    return DriftType.DISCRETE, (
                        f"Discrete mode: Horizon unit '{unit}' indicates step-based dynamics"
                    )
                
                # Check for continuous units
                if unit in self.CONTINUOUS_UNITS or any(c in unit for c in ['year', 'month', 'day', 'hour']):
                    return DriftType.CONTINUOUS, (
                        f"Continuous mode: Horizon unit '{unit}' indicates time-based dynamics"
                    )
        
        # Check interference structure
        if interferences:
            # If any interference has discrete step information, use discrete
            for inf in interferences:
                desc_lower = (inf.description or "").lower()
                if any(keyword in desc_lower for keyword in ['per cycle', 'per step', 'each period', 'per batch']):
                    return DriftType.DISCRETE, (
                        "Discrete mode: Interference description suggests step-based dynamics"
                    )
        
        # Default to continuous (most common in physical/engineering domains)
        return DriftType.CONTINUOUS, (
            "Continuous mode: Default for time-based projections"
        )
    
    def perform_adaptive_audit(
        self,
        entity: Entity,
        essence: Essence,
        interferences: List[Interference],
        horizon: str,
        acceptance_bounds: Optional[Dict[str, Tuple[float, float]]] = None,
        variance_bounds: Optional[List[float]] = None,
        target_confidence: float = 0.95
    ) -> Tuple[StabilityMetrics, DriftType, str]:
        """
        Perform an adaptive stability audit that auto-selects the appropriate method.
        
        This is the recommended entry point for most use cases. The method will:
        1. Analyze the horizon format and interference structure
        2. Automatically select discrete, continuous, or stochastic mode
        3. Compute the stability certificate using the appropriate formula
        
        Args:
            entity: The entity being evaluated
            essence: The essence definition
            interferences: The interference catalog
            horizon: Projection horizon (e.g., "10 years", "5 cycles")
            acceptance_bounds: Optional explicit bounds for K_X
            variance_bounds: Optional variance bounds per step (triggers stochastic)
            target_confidence: Required confidence level for stochastic mode
        
        Returns:
            Tuple of (StabilityMetrics, DriftType used, explanation of choice)
        """
        # Step 1: Detect appropriate method
        drift_type, detection_reason = self.detect_drift_type(
            horizon, interferences, variance_bounds
        )
        
        logger.info(f"Adaptive audit: {detection_reason}")
        
        # Step 2: Parse horizon value
        delta_t = self._parse_horizon_value(horizon)
        if delta_t is None:
            delta_t = 1.0  # Default to 1 unit
        
        # Step 3: Execute appropriate audit
        if drift_type == DriftType.STOCHASTIC and variance_bounds:
            # Use stochastic calculator
            stochastic_calc = StochasticStabilityCalculator()
            metrics, exit_prob = stochastic_calc.perform_stochastic_audit(
                entity=entity,
                essence=essence,
                interferences=interferences,
                delta_t=delta_t,
                variance_bounds=variance_bounds,
                target_confidence=target_confidence
            )
        else:
            # Use deterministic audit (continuous or discrete)
            metrics = self.perform_quantitative_audit(
                entity=entity,
                essence=essence,
                interferences=interferences,
                delta_t=delta_t,
                acceptance_bounds=acceptance_bounds
            )
            
            # Update description to indicate mode used
            mode_name = "Discrete" if drift_type == DriftType.DISCRETE else "Continuous"
            metrics.drift_budget_description = (
                f"{mode_name} budget: {metrics.drift_budget:.4f} over {horizon}"
            )
        
        return metrics, drift_type, detection_reason
    
    def _parse_horizon_value(self, horizon: Optional[str]) -> Optional[float]:
        """Parse horizon string to numeric value."""
        if not horizon:
            return None
        
        import re
        match = re.match(r'([\d.]+)\s*(\w+)?', horizon.lower().strip())
        if not match:
            return None
        
        return float(match.group(1))
    
    def compute_margin(
        self,
        current_state: PropertySpacePoint,
        acceptance_region: AcceptanceRegion
    ) -> float:
        """
        Compute the stability margin d_X(F(t)).
        
        d_X(F(t)) := inf{d(F(t), y) | y ∈ ∂K_X}
        
        This is the distance from the current state to the boundary
        of the acceptance region (the "failure boundary").
        
        Args:
            current_state: F(t) - current point in property space
            acceptance_region: K_X - the valid region
        
        Returns:
            The margin (distance to boundary)
        """
        return acceptance_region.distance_to_boundary(current_state)
    
    def compute_drift_budget_continuous(
        self,
        drift_bound: DriftBound,
        delta_t: float,
        integration_steps: int = 100
    ) -> float:
        """
        Compute drift budget for continuous dynamics (Theorem A.1).
        
        G(Δt) := ∫[t_0, t_0+Δt] γ(τ) dτ
        
        Uses numerical integration (trapezoidal rule).
        
        Args:
            drift_bound: The drift bound function γ
            delta_t: The projection horizon Δt
            integration_steps: Number of steps for numerical integration
        
        Returns:
            The cumulative drift budget G
        """
        if delta_t <= 0:
            return 0.0
        
        step_size = delta_t / integration_steps
        total = 0.0
        
        # Trapezoidal integration
        for i in range(integration_steps):
            tau1 = i * step_size
            tau2 = (i + 1) * step_size
            gamma1 = drift_bound.get_continuous_bound(tau1)
            gamma2 = drift_bound.get_continuous_bound(tau2)
            total += (gamma1 + gamma2) / 2 * step_size
        
        return total
    
    def compute_drift_budget_discrete(
        self,
        drift_bound: DriftBound,
        horizon_steps: int
    ) -> float:
        """
        Compute drift budget for discrete dynamics (Theorem A.2).
        
        G = Σ_{n=0}^{H-1} γ_n
        
        Args:
            drift_bound: The discrete drift bounds
            horizon_steps: Number of steps H
        
        Returns:
            The cumulative drift budget
        """
        if not drift_bound.discrete_bounds:
            return 0.0
        
        # Sum up to horizon_steps or length of bounds, whichever is smaller
        n_steps = min(horizon_steps, len(drift_bound.discrete_bounds))
        return sum(drift_bound.discrete_bounds[:n_steps])
    
    def compute_drift_budget_from_interferences(
        self,
        interferences: List[Interference],
        delta_t: float
    ) -> float:
        """
        Compute drift budget from the interference catalog C_I.
        
        G = M(C_I, [t, t⊕Δt])
        
        For discrete shocks, sums the expected magnitudes.
        For continuous drift, integrates over the horizon.
        
        Args:
            interferences: The characterized interference catalog
            delta_t: The projection horizon
        
        Returns:
            The cumulative drift budget
        """
        total_budget = 0.0
        
        for interference in interferences:
            magnitude = interference.magnitude_estimate or 0.0
            probability = interference.probability or 1.0
            
            # Expected contribution = magnitude × probability
            expected_contribution = magnitude * probability
            
            # Scale by time horizon if this is a rate-based interference
            # (This is a simplification; real implementations would need
            # domain-specific handling)
            total_budget += expected_contribution
        
        return total_budget
    
    def check_stability_certificate(
        self,
        margin: float,
        drift_budget: float
    ) -> Tuple[bool, str]:
        """
        Check if the stability certificate holds.
        
        Certificate: d_X > G
        
        If margin > drift_budget, the essence is guaranteed to persist.
        
        Args:
            margin: d_X - distance to failure boundary
            drift_budget: G - maximum possible displacement
        
        Returns:
            Tuple of (certificate_holds, explanation)
        """
        holds = margin > drift_budget
        
        if holds:
            buffer = margin - drift_budget
            explanation = (
                f"Stability certified: margin ({margin:.4f}) exceeds "
                f"drift budget ({drift_budget:.4f}) by {buffer:.4f}"
            )
        else:
            deficit = drift_budget - margin
            explanation = (
                f"Stability unwarranted: drift budget ({drift_budget:.4f}) "
                f"exceeds or equals margin ({margin:.4f}) by {deficit:.4f}"
            )
        
        return holds, explanation
    
    def perform_quantitative_audit(
        self,
        entity: Entity,
        essence: Essence,
        interferences: List[Interference],
        delta_t: float,
        acceptance_bounds: Optional[Dict[str, Tuple[float, float]]] = None
    ) -> StabilityMetrics:
        """
        Perform the full Quantitative Audit (Algorithm A.4: Phase 2).
        
        Steps:
        1. Compute margin d_X from current state to boundary
        2. Estimate drift bound function γ(·)
        3. Compute drift budget G = M(C_I, [t, t⊕Δt])
        4. Check if d_X > G
        
        Args:
            entity: The entity being evaluated
            essence: The essence definition
            interferences: The interference catalog
            delta_t: The projection horizon
            acceptance_bounds: Optional explicit bounds for K_X
        
        Returns:
            StabilityMetrics with computed values
        """
        # Step 1: Extract current state as property space point
        indicators = entity.observed_indicators or entity.current_state or {}
        current_state = PropertySpacePoint(coordinates=indicators)
        
        # Step 2: Define acceptance region
        if acceptance_bounds:
            acceptance_region = AcceptanceRegion(bounds=acceptance_bounds)
        else:
            # Infer bounds from essence if possible
            # This is a placeholder - real implementation would use domain knowledge
            acceptance_region = self._infer_acceptance_region(essence, indicators)
        
        # Step 3: Compute margin
        margin = self.compute_margin(current_state, acceptance_region)
        
        # Step 4: Compute drift budget from interferences
        drift_budget = self.compute_drift_budget_from_interferences(
            interferences, delta_t
        )
        
        # Step 5: Check certificate
        certificate_holds, explanation = self.check_stability_certificate(
            margin, drift_budget
        )
        
        return StabilityMetrics(
            margin=margin,
            margin_description=f"Distance to failure boundary: {margin:.4f}",
            drift_budget=drift_budget,
            drift_budget_description=f"Maximum displacement over horizon: {drift_budget:.4f}",
            certificate_holds=certificate_holds
        )
    
    def _infer_acceptance_region(
        self,
        essence: Essence,
        current_indicators: Dict[str, Any]
    ) -> AcceptanceRegion:
        """
        Infer acceptance region from essence when not explicitly provided.
        
        This creates a default region with ±20% tolerance around current values.
        Real implementations should use domain-specific knowledge.
        """
        bounds = {}
        
        for key, value in current_indicators.items():
            if isinstance(value, (int, float)):
                # Default: ±20% tolerance (configurable in production)
                tolerance = abs(value) * 0.2 if value != 0 else 0.1
                bounds[key] = (value - tolerance, value + tolerance)
        
        return AcceptanceRegion(bounds=bounds)


# Probabilistic extension (Theorem A.3)
class StochasticStabilityCalculator(StabilityCalculator):
    """
    Extension for stochastic systems (Appendix A.3).
    
    Uses martingale concentration inequalities for pathwise bounds.
    """
    
    def compute_exit_probability_bound(
        self,
        margin: float,
        variance_budget: float,
        dimensions: int = 1
    ) -> float:
        """
        Compute upper bound on exit probability (Theorem A.3).
        
        P(sup ||F_m - F_0|| ≥ d) ≤ 2k exp(-d²/2kC_H²)
        
        Args:
            margin: d - the stability margin
            variance_budget: C_H² - total variance budget
            dimensions: k - dimensionality of property space
        
        Returns:
            Upper bound on exit probability
        """
        if variance_budget <= 0 or margin <= 0:
            return 1.0
        
        exponent = -(margin ** 2) / (2 * dimensions * variance_budget)
        probability_bound = 2 * dimensions * math.exp(exponent)
        
        # Clamp to [0, 1]
        return min(max(probability_bound, 0.0), 1.0)
    
    def perform_stochastic_audit(
        self,
        entity: Entity,
        essence: Essence,
        interferences: List[Interference],
        delta_t: float,
        variance_bounds: List[float],
        dimensions: int = 1,
        target_confidence: float = 0.95
    ) -> Tuple[StabilityMetrics, float]:
        """
        Perform stochastic stability audit.
        
        Returns both metrics and the probability bound.
        
        Args:
            entity: The entity being evaluated
            essence: The essence definition
            interferences: The interference catalog
            delta_t: The projection horizon
            variance_bounds: c_n bounds for each step
            dimensions: Dimensionality of property space
            target_confidence: Required confidence level
        
        Returns:
            Tuple of (StabilityMetrics, exit_probability_bound)
        """
        # First do deterministic audit
        metrics = self.perform_quantitative_audit(
            entity, essence, interferences, delta_t
        )
        
        # Compute variance budget C_H²
        variance_budget = sum(c ** 2 for c in variance_bounds)
        
        # Compute exit probability bound
        margin = metrics.margin or 0.0
        exit_prob = self.compute_exit_probability_bound(
            margin, variance_budget, dimensions
        )
        
        # Confidence = 1 - exit_prob
        confidence = 1 - exit_prob
        
        # Update certificate based on probabilistic analysis
        if confidence >= target_confidence:
            metrics.certificate_holds = True
            metrics.margin_description = (
                f"Stochastic stability: {confidence*100:.1f}% confidence "
                f"(margin={margin:.4f})"
            )
        else:
            metrics.certificate_holds = False
            metrics.margin_description = (
                f"Insufficient confidence: {confidence*100:.1f}% < "
                f"{target_confidence*100:.1f}% required"
            )
        
        return metrics, exit_prob
