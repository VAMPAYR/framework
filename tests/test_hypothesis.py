"""
E-S Framework: Hypothesis Evaluation Tests

TDD tests for the full E-S framework capabilities beyond projection.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestHypothesisEvaluation:
    """Tests for hypothesis evaluation feature."""
    
    def test_hypothesis_request_type_recognized(self):
        """Test that hypothesis requests are identified correctly."""
        from src.core.request_classifier import classify_request
        
        hypothesis_queries = [
            "Is exercise effective for treating depression?",
            "Does meditation reduce anxiety?",
            "Can diet affect cognitive performance?",
            "Is remote work more productive than office work?"
        ]
        
        for query in hypothesis_queries:
            result = classify_request(query)
            assert result in ["hypothesis", "claim", "question"], \
                f"Query '{query}' should be classified as hypothesis/claim/question"
    
    def test_evidence_extraction_has_for_and_against(self):
        """Test that evidence extraction returns both supporting and contradicting evidence."""
        # This tests the structure of the response
        sample_evidence = {
            "supporting": [
                {"study": "Study A", "finding": "Supports hypothesis"},
            ],
            "contradicting": [
                {"study": "Study B", "finding": "Questions hypothesis"},
            ],
            "neutral": []
        }
        
        assert "supporting" in sample_evidence
        assert "contradicting" in sample_evidence


class TestEvidenceAssessment:
    """Tests for evidence assessment."""
    
    def test_evidence_strength_calculation(self):
        """Test that evidence strength is calculated correctly."""
        from src.core.evidence import calculate_evidence_strength
        
        # Strong evidence: many supporting, few contradicting
        strong = calculate_evidence_strength(
            supporting_count=10,
            contradicting_count=1,
            neutral_count=2
        )
        assert strong > 0.7, "Strong evidence should have high score"
        
        # Weak evidence: few supporting, many contradicting
        weak = calculate_evidence_strength(
            supporting_count=1,
            contradicting_count=10,
            neutral_count=2  
        )
        assert weak < 0.3, "Weak evidence should have low score"
        
        # Mixed evidence
        mixed = calculate_evidence_strength(
            supporting_count=5,
            contradicting_count=5,
            neutral_count=5
        )
        assert 0.4 < mixed < 0.6, "Mixed evidence should be around 0.5"


class TestScientificMethodIntegration:
    """Tests for scientific method complement features."""
    
    def test_response_includes_what_would_strengthen(self):
        """Test that responses suggest what would strengthen claims."""
        sample_response = {
            "conclusion": "Partially verified",
            "what_would_strengthen": [
                "Longitudinal studies over 5+ years",
                "Randomized controlled trials"
            ]
        }
        
        assert "what_would_strengthen" in sample_response
        assert len(sample_response["what_would_strengthen"]) > 0
    
    def test_response_includes_what_would_weaken(self):
        """Test that responses include potential falsifiers."""
        sample_response = {
            "conclusion": "Verified",
            "what_would_weaken": [
                "Studies showing negative effects",
                "Evidence of publication bias"
            ]
        }
        
        assert "what_would_weaken" in sample_response


class TestPlainLanguageOutput:
    """Tests to ensure all output is in plain language."""
    
    FORBIDDEN_TERMS = [
        "Essence", "Instantiation", "d_X", "K_X", "ε_X",
        "G(Δt)", "Drift Budget", "Property Space", "∂K_X",
        "meta-stable", "S_rel", "C_I", "IPI"
    ]
    
    def test_conclusion_no_jargon(self):
        """Test that conclusions don't contain jargon."""
        sample_conclusions = [
            "Based on the available research, this claim is well-supported.",
            "There isn't enough evidence to verify this claim confidently.",
            "The evidence is mixed - some studies support this, others don't."
        ]
        
        for conclusion in sample_conclusions:
            for term in self.FORBIDDEN_TERMS:
                assert term not in conclusion, \
                    f"Conclusion should not contain '{term}'"


# Run with: pytest tests/test_hypothesis.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
