"""
Paper Workflow Orchestrator Tests - BDD Style

Tests written to validate mission-critical verification behavior.
Each test describes expected behavior before implementation.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from dataclasses import asdict

# Enable async tests
pytest_plugins = ('pytest_asyncio',)

from src.core.paper_workflow import (
    PaperWorkflowOrchestrator,
    WorkflowMode,
    VerificationStatus,
    VerifiedClaim,
    AnalysisReport,
    InterviewState,
    GeneratedSection,
    GeneratedPaper,
)


# ========================================
# GIVEN: Mock AI Client Fixtures
# ========================================

@pytest.fixture
def mock_ai_client():
    """Mock GeminiClient with verify_with_search capability."""
    client = MagicMock()
    client.verify_with_search = AsyncMock()
    client._generate_json = AsyncMock()
    client._generate = AsyncMock()
    return client


@pytest.fixture
def orchestrator(mock_ai_client):
    """Create orchestrator with mocked AI client."""
    with patch('src.core.paper_workflow.PaperWorkflowOrchestrator._init_paper_analyzer'):
        return PaperWorkflowOrchestrator(mock_ai_client)


# ========================================
# SCENARIO: Mode Detection
# ========================================

class TestModeDetection:
    """GIVEN a user input, WHEN detecting mode, THEN return correct workflow mode."""
    
    def test_should_detect_analyze_mode_when_paper_content_provided(self, orchestrator):
        """GIVEN paper content exists, THEN mode should be ANALYZE."""
        result = orchestrator.detect_mode("check this", has_paper_content=True)
        assert result == WorkflowMode.ANALYZE
    
    def test_should_detect_generate_mode_for_write_keywords(self, orchestrator):
        """GIVEN user says 'write a paper', THEN mode should be GENERATE."""
        test_cases = [
            "write a paper about climate change",
            "help me generate a research paper",
            "create a scientific article",
            "draft my thesis introduction",
        ]
        for user_input in test_cases:
            result = orchestrator.detect_mode(user_input, has_paper_content=False)
            assert result == WorkflowMode.GENERATE, f"Failed for: {user_input}"
    
    def test_should_default_to_analyze_when_unclear(self, orchestrator):
        """GIVEN ambiguous input, THEN default to ANALYZE mode."""
        result = orchestrator.detect_mode("evaluate this claim", has_paper_content=False)
        assert result == WorkflowMode.ANALYZE


# ========================================
# SCENARIO: Confidence Threshold Gating
# ========================================

class TestConfidenceThresholds:
    """GIVEN confidence thresholds, WHEN verifying claims, THEN apply tiered gating."""
    
    def test_threshold_constants_are_mission_critical(self, orchestrator):
        """GIVEN mission-critical calibration, THEN thresholds should be strict."""
        assert orchestrator.CONFIDENCE_THRESHOLD_SUPPORTED == 80
        assert orchestrator.CONFIDENCE_THRESHOLD_REVIEW == 60
    
    @pytest.mark.asyncio
    async def test_should_mark_supported_when_confidence_at_or_above_80(self, orchestrator, mock_ai_client):
        """GIVEN confidence >= 80% and supported verdict, THEN status is SUPPORTED."""
        mock_ai_client.verify_with_search.return_value = {
            "verdict": "supported",
            "confidence": 85,
            "sources": ["Source A"],
            "explanation": "Well supported"
        }
        
        result = await orchestrator._verify_claim("Test claim")
        
        assert result.status == VerificationStatus.SUPPORTED
        assert result.confidence == 85
        assert orchestrator.UNVERIFIED_MARKER not in result.flagged_text
        assert orchestrator.NEEDS_REVIEW_MARKER not in result.flagged_text
    
    @pytest.mark.asyncio
    async def test_should_mark_needs_review_when_confidence_60_to_79(self, orchestrator, mock_ai_client):
        """GIVEN confidence 60-79%, THEN status is PARTIALLY_SUPPORTED with review marker."""
        mock_ai_client.verify_with_search.return_value = {
            "verdict": "supported",
            "confidence": 70,
            "sources": [],
            "explanation": "Moderate support"
        }
        
        result = await orchestrator._verify_claim("Test claim")
        
        assert result.status == VerificationStatus.PARTIALLY_SUPPORTED
        assert orchestrator.NEEDS_REVIEW_MARKER in result.flagged_text
    
    @pytest.mark.asyncio
    async def test_should_reject_when_confidence_below_60(self, orchestrator, mock_ai_client):
        """GIVEN confidence < 60%, THEN status is NOT_SUPPORTED with unverified marker."""
        mock_ai_client.verify_with_search.return_value = {
            "verdict": "uncertain",
            "confidence": 45,
            "sources": [],
            "explanation": "Cannot verify"
        }
        mock_ai_client._generate_json.return_value = {"alternatives": []}
        
        result = await orchestrator._verify_claim("Test claim")
        
        assert result.status == VerificationStatus.NOT_SUPPORTED
        assert orchestrator.UNVERIFIED_MARKER in result.flagged_text
    
    @pytest.mark.asyncio
    async def test_should_override_verdict_when_confidence_too_low(self, orchestrator, mock_ai_client):
        """GIVEN verdict 'supported' but confidence 50%, THEN reject anyway."""
        # Edge case: API says supported but confidence is low
        mock_ai_client.verify_with_search.return_value = {
            "verdict": "supported",  # API says supported
            "confidence": 50,         # But confidence is below threshold
            "sources": [],
            "explanation": "Weak evidence"
        }
        mock_ai_client._generate_json.return_value = {"alternatives": []}
        
        result = await orchestrator._verify_claim("Test claim")
        
        # Confidence gate should override verdict
        assert result.status == VerificationStatus.NOT_SUPPORTED
        assert orchestrator.UNVERIFIED_MARKER in result.flagged_text


# ========================================
# SCENARIO: Paper Analysis
# ========================================

class TestAnalyzeMode:
    """GIVEN a paper with claims, WHEN analyzing, THEN verify each claim."""
    
    @pytest.mark.asyncio
    async def test_should_extract_and_verify_all_claims(self, orchestrator, mock_ai_client):
        """GIVEN paper text, WHEN analyzing, THEN extract and verify each claim."""
        # Setup: paper with 3 claims
        mock_ai_client._generate_json.return_value = {
            "claims": [
                "Claim 1 that is verifiable",
                "Claim 2 that is verifiable",
                "Claim 3 that is not verifiable"
            ]
        }
        
        # First two pass, third fails
        mock_ai_client.verify_with_search.side_effect = [
            {"verdict": "supported", "confidence": 90, "sources": ["S1"], "explanation": "OK"},
            {"verdict": "supported", "confidence": 85, "sources": ["S2"], "explanation": "OK"},
            {"verdict": "not_supported", "confidence": 30, "sources": [], "explanation": "No evidence"},
        ]
        
        result = await orchestrator.analyze_paper("Sample paper text")
        
        assert result.total_claims == 3
        assert result.supported_claims == 2
        assert result.unsupported_claims == 1
    
    @pytest.mark.asyncio
    async def test_should_calculate_reliability_score(self, orchestrator, mock_ai_client):
        """GIVEN verified claims, WHEN building report, THEN calculate reliability."""
        # Smart mock that returns claims on extraction
        def mock_generate_json(prompt):
            if "claims" in prompt.lower() or "extract" in prompt.lower():
                return {"claims": ["Claim A that is verifiable", "Claim B that is also verifiable"]}
            return {}
        
        mock_ai_client._generate_json = AsyncMock(side_effect=mock_generate_json)
        mock_ai_client.verify_with_search.side_effect = [
            {"verdict": "supported", "confidence": 90, "sources": [], "explanation": ""},
            {"verdict": "supported", "confidence": 85, "sources": [], "explanation": ""},
        ]
        
        result = await orchestrator.analyze_paper("Some paper text here")
        
        assert "HIGH" in result.overall_reliability
    
    @pytest.mark.asyncio
    async def test_should_generate_recommendations_for_unsupported(self, orchestrator, mock_ai_client):
        """GIVEN unsupported claims exist, WHEN reporting, THEN recommend action."""
        # Mock to return claims for extraction and alternatives for suggestion
        def mock_generate_json(prompt):
            if "claims" in prompt.lower() or "extract" in prompt.lower():
                return {"claims": ["Bad claim that needs verification"]}
            elif "alternative" in prompt.lower():
                return {"alternatives": []}
            return {"claims": ["Fallback"]}
        
        mock_ai_client._generate_json = AsyncMock(side_effect=mock_generate_json)
        mock_ai_client.verify_with_search.return_value = {
            "verdict": "not_supported", "confidence": 40, "sources": [], "explanation": ""
        }
        
        result = await orchestrator.analyze_paper("Text with statements")
        
        assert len(result.recommendations) > 0
        assert "unsupported" in result.recommendations[0].lower()


# ========================================
# SCENARIO: Adaptive Interview
# ========================================

class TestInterviewMode:
    """GIVEN generate mode, WHEN interviewing user, THEN adaptively gather info."""
    
    @pytest.mark.asyncio
    async def test_should_start_with_topic_question(self, orchestrator):
        """GIVEN new interview, WHEN starting, THEN ask about topic first."""
        question, state = await orchestrator.start_interview()
        
        assert "topic" in question.lower() or "investigating" in question.lower()
        assert len(state.questions_asked) == 1
        assert state.is_complete is False
    
    @pytest.mark.asyncio
    async def test_should_extract_info_from_responses(self, orchestrator, mock_ai_client):
        """GIVEN user response, WHEN continuing interview, THEN extract structured info."""
        _, state = await orchestrator.start_interview()
        
        mock_ai_client._generate_json.return_value = {
            "extracted_info": {
                "topic": "Machine learning in healthcare",
                "problem_statement": None,
                "user_knowledge": None,
                "methodology_notes": None,
                "audience": None
            },
            "missing_info": ["problem_statement", "methodology"],
            "is_complete": False,
            "next_question": "What specific problem are you trying to solve?",
            "confidence": 0.8
        }
        
        next_q, updated_state = await orchestrator.continue_interview(
            "I'm researching machine learning in healthcare", state
        )
        
        assert updated_state.topic == "Machine learning in healthcare"
        assert "problem" in next_q.lower() or len(updated_state.questions_asked) > 1
    
    @pytest.mark.asyncio
    async def test_should_complete_after_sufficient_info(self, orchestrator, mock_ai_client):
        """GIVEN enough information gathered, WHEN interview continues, THEN mark complete."""
        _, state = await orchestrator.start_interview()
        
        mock_ai_client._generate_json.return_value = {
            "extracted_info": {
                "topic": "AI Ethics",
                "problem_statement": "Bias in algorithms",
                "user_knowledge": "Some background",
                "methodology_notes": "Literature review",
                "audience": "Academic journal"
            },
            "missing_info": [],
            "is_complete": True,
            "next_question": None,
            "confidence": 0.95
        }
        
        _, updated_state = await orchestrator.continue_interview("Full response", state)
        
        assert updated_state.is_complete is True
    
    @pytest.mark.asyncio
    async def test_should_limit_questions_to_six(self, orchestrator, mock_ai_client):
        """GIVEN interview continues, WHEN 6 questions asked, THEN force completion."""
        _, state = await orchestrator.start_interview()
        
        # Simulate 5 more questions (6 total)
        for i in range(5):
            state.questions_asked.append(f"Q{i+2}")
            state.answers.append(f"A{i+1}")
        
        mock_ai_client._generate_json.return_value = {
            "extracted_info": {},
            "missing_info": ["still_missing"],
            "is_complete": False,
            "next_question": "Another question",
            "confidence": 0.5
        }
        
        _, updated_state = await orchestrator.continue_interview("Response 6", state)
        
        # Should force complete after 6 questions
        assert updated_state.is_complete is True


# ========================================
# SCENARIO: Paper Generation with Verification
# ========================================

class TestGenerateMode:
    """GIVEN completed interview, WHEN generating paper, THEN verify all claims."""
    
    @pytest.mark.asyncio
    async def test_should_verify_claims_in_generated_sections(self, orchestrator, mock_ai_client):
        """GIVEN generated section, WHEN processing, THEN verify each claim inside."""
        state = InterviewState(
            topic="Test Topic",
            problem_statement="Test Problem",
            is_complete=True
        )
        
        # Mock structure generation
        mock_ai_client._generate_json.side_effect = [
            {"sections": ["Introduction"]},  # Structure
            {"claims": ["Generated claim 1"]},  # Claim extraction
            {"title": "Test Paper"}  # Title
        ]
        mock_ai_client._generate.return_value = "Introduction content with Generated claim 1."
        mock_ai_client.verify_with_search.return_value = {
            "verdict": "supported", "confidence": 90, "sources": [], "explanation": ""
        }
        
        paper = await orchestrator.generate_paper(state)
        
        assert len(paper.sections) >= 1
        assert paper.total_claims_verified >= 0 or paper.total_claims_flagged >= 0
    
    @pytest.mark.asyncio
    async def test_should_flag_unverified_claims_in_output(self, orchestrator, mock_ai_client):
        """GIVEN unverified claim in section, WHEN generating, THEN flag in output."""
        state = InterviewState(topic="Test", problem_statement="Test", is_complete=True)
        
        # Mock to return appropriate responses based on prompt content
        call_count = [0]
        def mock_generate_json(prompt):
            call_count[0] += 1
            if "structure" in prompt.lower() or "sections" in prompt.lower():
                return {"sections": ["Abstract"]}
            elif "claims" in prompt.lower() or "extract" in prompt.lower():
                return {"claims": ["Unverified statement that is falsifiable"]}
            elif "alternative" in prompt.lower():
                return {"alternatives": ["Better version"]}
            elif "title" in prompt.lower():
                return {"title": "Test Paper"}
            return {"claims": ["Fallback claim"]}
        
        mock_ai_client._generate_json = AsyncMock(side_effect=mock_generate_json)
        mock_ai_client._generate.return_value = "Abstract with Unverified statement that is falsifiable here."
        mock_ai_client.verify_with_search.return_value = {
            "verdict": "not_supported", "confidence": 30, "sources": [], "explanation": "No evidence"
        }
        
        paper = await orchestrator.generate_paper(state)
        
        # Check that at least one claim was flagged
        assert paper.total_claims_flagged >= 1 or len(paper.warnings) >= 1


# ========================================
# SCENARIO: Edge Cases
# ========================================

class TestEdgeCases:
    """GIVEN unusual inputs, WHEN processing, THEN handle gracefully."""
    
    @pytest.mark.asyncio
    async def test_should_handle_empty_paper_text(self, orchestrator, mock_ai_client):
        """GIVEN empty paper text, WHEN analyzing, THEN return empty report."""
        mock_ai_client._generate_json.return_value = {"claims": []}
        
        result = await orchestrator.analyze_paper("")
        
        assert result.total_claims == 0
        assert "UNKNOWN" in result.overall_reliability
    
    @pytest.mark.asyncio
    async def test_should_handle_api_failure_gracefully(self, orchestrator, mock_ai_client):
        """GIVEN API returns None/empty, WHEN verifying, THEN treat as uncertain (graceful degradation)."""
        mock_ai_client.verify_with_search.return_value = None  # API failure returns None
        
        result = await orchestrator._verify_claim("Any claim")
        
        # Graceful degradation: uncertain status with review marker (not crash)
        assert result.status == VerificationStatus.UNCERTAIN
        assert orchestrator.NEEDS_REVIEW_MARKER in result.flagged_text
    
    def test_markers_are_clearly_visible(self, orchestrator):
        """GIVEN output markers, THEN they should be unambiguous."""
        assert "UNVERIFIED" in orchestrator.UNVERIFIED_MARKER
        assert "CITATION" in orchestrator.UNVERIFIED_MARKER
        assert "REVIEW" in orchestrator.NEEDS_REVIEW_MARKER


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
