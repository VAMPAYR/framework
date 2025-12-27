"""
E-S Framework: Core Audit Engine Tests

Tests for the E-S Projection Audit algorithm.
"""

import pytest
from datetime import datetime

from src.core.models import (
    AuditPhase, FailureCode,
    Entity, Projection, Essence, Law, Condition,
    PhaseResult, AuditResult, AuditRequest
)
from src.core.audit_engine import ESProjectionAudit


class TestModels:
    """Test data model creation and validation."""
    
    def test_entity_creation(self):
        """Test creating an Entity."""
        entity = Entity(
            description="A transistor circuit",
            kind="CMOS Inverter",
            current_state={"voltage": 1.2, "temperature": 25}
        )
        assert entity.description == "A transistor circuit"
        assert entity.kind == "CMOS Inverter"
        assert entity.current_state["voltage"] == 1.2
    
    def test_essence_creation(self):
        """Test creating an Essence definition."""
        essence = Essence(
            kind_name="CMOS Inverter",
            essential_properties=[
                "threshold voltage within tolerance",
                "gate oxide integrity"
            ],
            indicator_function="Measure Vth_n and Vth_p"
        )
        assert essence.kind_name == "CMOS Inverter"
        assert len(essence.essential_properties) == 2
    
    def test_law_creation(self):
        """Test creating a Law."""
        law = Law(
            statement="Ohm's Law: V = IR",
            domain="physics",
            confidence=0.99,
            meta_stable=True
        )
        assert law.domain == "physics"
        assert law.confidence == 0.99
        assert law.meta_stable is True
    
    def test_phase_result_creation(self):
        """Test creating a PhaseResult."""
        result = PhaseResult(
            phase=AuditPhase.INSTANTIATION,
            passed=True,
            reasoning="Entity instantiates the essence",
            confidence=0.85
        )
        assert result.phase == AuditPhase.INSTANTIATION
        assert result.passed is True
        assert result.failure_code is None
    
    def test_phase_result_failure(self):
        """Test creating a failed PhaseResult."""
        result = PhaseResult(
            phase=AuditPhase.STABILITY,
            passed=False,
            failure_code=FailureCode.STABILITY_UNWARRANTED,
            reasoning="Margin insufficient for horizon",
            confidence=0.6
        )
        assert result.passed is False
        assert result.failure_code == FailureCode.STABILITY_UNWARRANTED
    
    def test_audit_result_creation(self):
        """Test creating an AuditResult."""
        result = AuditResult(
            entity=Entity(description="Test entity"),
            projection=Projection(
                behavior_description="Will remain functional",
                horizon_description="1 year"
            )
        )
        assert result.success is False  # Default
        assert result.entity.description == "Test entity"
        assert result.id is not None


class TestAuditEngine:
    """Test the audit engine logic."""
    
    @pytest.fixture
    def engine(self):
        """Create an audit engine without AI client."""
        return ESProjectionAudit(ai_client=None)
    
    def test_engine_initialization(self, engine):
        """Test engine initialization."""
        assert engine.confidence_threshold == 0.80
        assert engine.ai_client is None
    
    def test_failure_code_values(self):
        """Test all failure codes have string values."""
        assert FailureCode.INSTANTIATION_FAILURE.value == "instantiation_failure"
        assert FailureCode.STABILITY_UNWARRANTED.value == "stability_unwarranted"
        assert FailureCode.CONDITIONS_FAILURE.value == "conditions_failure"
        assert FailureCode.LAWS_UNSTABLE.value == "laws_unstable"
        assert FailureCode.INSUFFICIENT_DATA.value == "insufficient_data"
    
    def test_audit_phase_order(self):
        """Test audit phases are in correct order."""
        phases = list(AuditPhase)
        assert phases[0] == AuditPhase.INSTANTIATION
        assert phases[1] == AuditPhase.STABILITY
        assert phases[2] == AuditPhase.CONDITIONS
        assert phases[3] == AuditPhase.LAWS
        assert phases[4] == AuditPhase.DEDUCTION


class TestAuditRequest:
    """Test audit request creation."""
    
    def test_basic_request(self):
        """Test creating a basic audit request."""
        request = AuditRequest(
            query="Will this medication remain effective?",
            horizon="6 months"
        )
        assert "medication" in request.query
        assert request.horizon == "6 months"
    
    def test_request_with_context(self):
        """Test request with additional context."""
        request = AuditRequest(
            query="Will the company survive?",
            entity_description="Tech startup with $1M runway",
            domain_hint="business",
            horizon="2 years",
            additional_context="Market is contracting"
        )
        assert request.domain_hint == "business"
        assert "startup" in request.entity_description


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
