"""
E-S Framework: Stability Calculator Tests

Tests for the Quantitative Audit (QA) from Appendix A.
"""

import pytest
import math

from src.core.stability_calculator import (
    StabilityCalculator,
    StochasticStabilityCalculator,
    PropertySpacePoint,
    AcceptanceRegion,
    DriftBound,
    DriftType
)
from src.core.models import Entity, Essence, Interference


class TestPropertySpacePoint:
    """Test PropertySpacePoint functionality."""
    
    def test_point_creation(self):
        """Test creating a point in property space."""
        point = PropertySpacePoint(coordinates={"x": 1.0, "y": 2.0})
        assert point.coordinates["x"] == 1.0
        assert point.coordinates["y"] == 2.0
    
    def test_distance_calculation(self):
        """Test Euclidean distance between points."""
        p1 = PropertySpacePoint(coordinates={"x": 0.0, "y": 0.0})
        p2 = PropertySpacePoint(coordinates={"x": 3.0, "y": 4.0})
        
        distance = p1.distance_to(p2)
        assert distance == 5.0  # 3-4-5 triangle
    
    def test_distance_same_point(self):
        """Test distance to self is zero."""
        p1 = PropertySpacePoint(coordinates={"x": 5.0, "y": 5.0})
        assert p1.distance_to(p1) == 0.0


class TestAcceptanceRegion:
    """Test AcceptanceRegion (K_X) functionality."""
    
    def test_contains_inside(self):
        """Test point inside region."""
        region = AcceptanceRegion(bounds={"x": (0.0, 10.0), "y": (0.0, 10.0)})
        point = PropertySpacePoint(coordinates={"x": 5.0, "y": 5.0})
        
        assert region.contains(point) is True
    
    def test_contains_outside(self):
        """Test point outside region."""
        region = AcceptanceRegion(bounds={"x": (0.0, 10.0), "y": (0.0, 10.0)})
        point = PropertySpacePoint(coordinates={"x": 15.0, "y": 5.0})
        
        assert region.contains(point) is False
    
    def test_contains_on_boundary(self):
        """Test point on boundary (should be inside for open set)."""
        region = AcceptanceRegion(bounds={"x": (0.0, 10.0), "y": (0.0, 10.0)})
        point = PropertySpacePoint(coordinates={"x": 0.0, "y": 5.0})
        
        # Boundary is technically inside for our implementation
        assert region.contains(point) is True
    
    def test_distance_to_boundary(self):
        """Test margin calculation (d_X)."""
        region = AcceptanceRegion(bounds={"x": (0.0, 10.0), "y": (0.0, 10.0)})
        point = PropertySpacePoint(coordinates={"x": 5.0, "y": 5.0})
        
        margin = region.distance_to_boundary(point)
        assert margin == 5.0  # Distance to nearest boundary
    
    def test_distance_to_boundary_asymmetric(self):
        """Test margin with asymmetric position."""
        region = AcceptanceRegion(bounds={"x": (0.0, 10.0), "y": (0.0, 10.0)})
        point = PropertySpacePoint(coordinates={"x": 2.0, "y": 5.0})
        
        margin = region.distance_to_boundary(point)
        assert margin == 2.0  # Closer to left boundary


class TestDriftBound:
    """Test DriftBound functionality."""
    
    def test_constant_rate(self):
        """Test constant drift rate."""
        drift = DriftBound(
            drift_type=DriftType.CONTINUOUS,
            constant_rate=0.1
        )
        
        assert drift.get_continuous_bound(0.0) == 0.1
        assert drift.get_continuous_bound(10.0) == 0.1
    
    def test_discrete_bounds(self):
        """Test discrete drift bounds."""
        drift = DriftBound(
            drift_type=DriftType.DISCRETE,
            discrete_bounds=[0.1, 0.2, 0.15, 0.25]
        )
        
        assert drift.get_discrete_bound(0) == 0.1
        assert drift.get_discrete_bound(1) == 0.2
        assert drift.get_discrete_bound(3) == 0.25


class TestStabilityCalculator:
    """Test the main StabilityCalculator."""
    
    @pytest.fixture
    def calculator(self):
        return StabilityCalculator()
    
    def test_compute_margin(self, calculator):
        """Test margin computation."""
        region = AcceptanceRegion(bounds={"x": (0.0, 10.0)})
        point = PropertySpacePoint(coordinates={"x": 7.0})
        
        margin = calculator.compute_margin(point, region)
        assert margin == 3.0  # 10 - 7 = 3 (distance to upper boundary)
    
    def test_drift_budget_continuous(self, calculator):
        """Test continuous drift budget computation (Theorem A.1)."""
        drift = DriftBound(
            drift_type=DriftType.CONTINUOUS,
            constant_rate=0.1
        )
        
        # G = ∫[0, 10] 0.1 dτ = 1.0
        budget = calculator.compute_drift_budget_continuous(drift, delta_t=10.0)
        assert abs(budget - 1.0) < 0.01  # Allow small numerical error
    
    def test_drift_budget_discrete(self, calculator):
        """Test discrete drift budget computation (Theorem A.2)."""
        drift = DriftBound(
            drift_type=DriftType.DISCRETE,
            discrete_bounds=[0.1, 0.2, 0.15, 0.25]
        )
        
        # G = Σγ_n = 0.1 + 0.2 + 0.15 + 0.25 = 0.7
        budget = calculator.compute_drift_budget_discrete(drift, horizon_steps=4)
        assert budget == 0.7
    
    def test_certificate_holds(self, calculator):
        """Test stability certificate passes when d_X > G."""
        margin = 5.0
        budget = 3.0
        
        holds, explanation = calculator.check_stability_certificate(margin, budget)
        
        assert holds is True
        assert "certified" in explanation.lower()
    
    def test_certificate_fails(self, calculator):
        """Test stability certificate fails when d_X <= G."""
        margin = 2.0
        budget = 5.0
        
        holds, explanation = calculator.check_stability_certificate(margin, budget)
        
        assert holds is False
        assert "unwarranted" in explanation.lower()
    
    def test_certificate_edge_case_equal(self, calculator):
        """Test certificate fails when margin equals budget (not strictly greater)."""
        margin = 5.0
        budget = 5.0
        
        holds, _ = calculator.check_stability_certificate(margin, budget)
        
        assert holds is False  # d_X > G requires strictly greater
    
    def test_full_quantitative_audit(self, calculator):
        """Test complete QA workflow."""
        entity = Entity(
            description="Test entity",
            observed_indicators={"voltage": 1.2, "temperature": 25.0}
        )
        
        essence = Essence(
            kind_name="CMOS Inverter",
            essential_properties=["threshold voltage within tolerance"]
        )
        
        interferences = [
            Interference(
                description="Thermal drift",
                domain="physics",
                magnitude_estimate=0.05,
                probability=0.8
            )
        ]
        
        # Define acceptance bounds (±20% tolerance)
        bounds = {
            "voltage": (0.96, 1.44),  # 1.2 ± 0.24
            "temperature": (20.0, 30.0)
        }
        
        metrics = calculator.perform_quantitative_audit(
            entity=entity,
            essence=essence,
            interferences=interferences,
            delta_t=1.0,
            acceptance_bounds=bounds
        )
        
        assert metrics.margin is not None
        assert metrics.drift_budget is not None
        assert metrics.certificate_holds is not None


class TestStochasticStabilityCalculator:
    """Test the stochastic extension (Theorem A.3)."""
    
    @pytest.fixture
    def stochastic_calculator(self):
        return StochasticStabilityCalculator()
    
    def test_exit_probability_bound(self, stochastic_calculator):
        """Test probabilistic exit bound computation."""
        margin = 2.0
        variance_budget = 0.25  # C_H²
        dimensions = 1
        
        prob_bound = stochastic_calculator.compute_exit_probability_bound(
            margin, variance_budget, dimensions
        )
        
        # P ≤ 2k exp(-d²/2kC_H²) = 2 * exp(-4 / 0.5) = 2 * exp(-8) ≈ 0.00067
        expected = 2 * math.exp(-8)
        assert abs(prob_bound - expected) < 1e-6
    
    def test_high_variance_increases_probability(self, stochastic_calculator):
        """Test that higher variance increases exit probability."""
        margin = 2.0
        
        low_var_prob = stochastic_calculator.compute_exit_probability_bound(
            margin, variance_budget=0.1, dimensions=1
        )
        
        high_var_prob = stochastic_calculator.compute_exit_probability_bound(
            margin, variance_budget=1.0, dimensions=1
        )
        
        assert high_var_prob > low_var_prob


class TestCMOSInverterExample:
    """Test with CMOS inverter example from Section 7.1 of the paper."""
    
    def test_cmos_stability_audit(self):
        """Test the CMOS inverter reliability projection."""
        calculator = StabilityCalculator()
        
        # From Section 7.1:
        # Device parameters: Vth_n = 0.35V, Vth_p = -0.35V
        # Design window: 0.30V to 0.40V for Vth_n
        # Initial tolerance: ±10mV
        # Failure limit: ±50mV from nominal
        # Remaining margin: 40mV
        # Predicted degradation over 10 years: 30mV
        
        entity = Entity(
            description="CMOS Inverter",
            observed_indicators={
                "Vth_n": 0.35,  # Current threshold voltage (V)
            }
        )
        
        essence = Essence(
            kind_name="Functional CMOS Inverter",
            essential_properties=[
                "threshold voltages within specification",
                "gate oxide integrity"
            ]
        )
        
        # Acceptance region: 0.30V to 0.40V
        bounds = {"Vth_n": (0.30, 0.40)}
        
        # Interference: HCI degradation causing 30mV shift over 10 years
        interferences = [
            Interference(
                description="Hot Carrier Injection (HCI)",
                domain="physics",
                magnitude_estimate=0.030,  # 30mV
                probability=1.0
            )
        ]
        
        metrics = calculator.perform_quantitative_audit(
            entity=entity,
            essence=essence,
            interferences=interferences,
            delta_t=10.0,
            acceptance_bounds=bounds
        )
        
        # Expected: margin = 0.05 (50mV), drift = 0.03 (30mV)
        # Certificate should hold: 0.05 > 0.03
        assert metrics.margin == pytest.approx(0.05, abs=1e-10)  # Distance to boundary
        assert metrics.drift_budget == pytest.approx(0.030, abs=1e-10)
        assert metrics.certificate_holds is True


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
