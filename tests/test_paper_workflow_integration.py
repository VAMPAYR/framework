"""
Paper Workflow - Flask Integration Tests

Tests the actual API endpoints with mock AI responses to verify
the full request/response flow works correctly.
"""

import pytest
import json
from unittest.mock import patch, AsyncMock, MagicMock


@pytest.fixture
def app():
    """Create Flask test app."""
    # Mock the AI client before importing
    with patch('src.ai.gemini_client.GeminiClient') as mock_gemini:
        mock_instance = MagicMock()
        mock_instance.is_available = True
        mock_instance.verify_with_search = AsyncMock(return_value={
            "verdict": "supported",
            "confidence": 85,
            "sources": ["https://example.com/source1"],
            "explanation": "This claim is supported by academic research."
        })
        mock_instance._generate_json = AsyncMock(return_value={
            "claims": ["Test claim 1", "Test claim 2"]
        })
        mock_gemini.return_value = mock_instance
        
        from src.ui.app import app
        app.config['TESTING'] = True
        yield app


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


class TestPaperWorkflowEndpoint:
    """Integration tests for /api/paper-workflow endpoint."""
    
    def test_analyze_returns_report(self, client):
        """GIVEN paper text, WHEN calling analyze, THEN return analysis report."""
        response = client.post('/api/paper-workflow',
            json={
                "action": "analyze",
                "paper_text": "Caffeine improves cognitive function by 15%."
            },
            content_type='application/json'
        )
        
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data.get("type") == "paper_analysis_report"
        assert "total_claims" in data
        assert "overall_reliability" in data
    
    def test_missing_data_returns_error(self, client):
        """GIVEN no data, WHEN calling endpoint, THEN return 400."""
        response = client.post('/api/paper-workflow',
            data='',
            content_type='application/json'
        )
        
        assert response.status_code == 400
    
    def test_invalid_action_returns_error(self, client):
        """GIVEN invalid action, WHEN calling endpoint, THEN return 400."""
        response = client.post('/api/paper-workflow',
            json={"action": "invalid_action"},
            content_type='application/json'
        )
        
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert "Unknown action" in data.get("error", "")
    
    def test_start_interview_returns_question(self, client):
        """GIVEN start_interview action, WHEN calling endpoint, THEN return first question."""
        response = client.post('/api/paper-workflow',
            json={"action": "start_interview"},
            content_type='application/json'
        )
        
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data.get("type") == "interview_question"
        assert "question" in data
        assert "state" in data


class TestPaperWorkflowPage:
    """Tests for /paper-workflow page route."""
    
    def test_page_loads(self, client):
        """GIVEN request to /paper-workflow, WHEN loading, THEN return 200."""
        response = client.get('/paper-workflow')
        
        assert response.status_code == 200
        assert b'Paper Workflow' in response.data


class TestHealthEndpoint:
    """Tests for /api/health endpoint."""
    
    def test_health_returns_status(self, client):
        """GIVEN health check request, WHEN calling endpoint, THEN return status."""
        response = client.get('/api/health')
        
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data.get("status") == "ok"


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
