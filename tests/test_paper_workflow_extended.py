"""
Paper Workflow - Additional Tests

Tests for batch processing, citation formatting, and API integration.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

pytest_plugins = ('pytest_asyncio',)


# ========================================
# BATCH PROCESSING TESTS
# ========================================

class TestBatchProcessing:
    """GIVEN multiple papers, WHEN batch analyzing, THEN process all sequentially."""
    
    @pytest.fixture
    def mock_ai_client(self):
        client = MagicMock()
        client.verify_with_search = AsyncMock()
        client._generate_json = AsyncMock()
        return client
    
    @pytest.fixture
    def orchestrator(self, mock_ai_client):
        with patch('src.core.paper_workflow.PaperWorkflowOrchestrator._init_paper_analyzer'):
            from src.core.paper_workflow import PaperWorkflowOrchestrator
            return PaperWorkflowOrchestrator(mock_ai_client)
    
    @pytest.mark.asyncio
    async def test_should_process_all_papers_in_batch(self, orchestrator, mock_ai_client):
        """GIVEN 3 papers, WHEN batch analyzing, THEN return 3 results."""
        mock_ai_client._generate_json.return_value = {"claims": ["Test claim"]}
        mock_ai_client.verify_with_search.return_value = {
            "verdict": "supported", "confidence": 90, "sources": [], "explanation": ""
        }
        
        papers = [
            {"id": "paper1", "text": "Paper 1 content"},
            {"id": "paper2", "text": "Paper 2 content"},
            {"id": "paper3", "text": "Paper 3 content"},
        ]
        
        results = await orchestrator.batch_analyze_papers(papers)
        
        assert len(results) == 3
        assert all(r["status"] == "success" for r in results)
        assert results[0]["paper_id"] == "paper1"
    
    @pytest.mark.asyncio
    async def test_should_call_progress_callback(self, orchestrator, mock_ai_client):
        """GIVEN progress callback, WHEN batch analyzing, THEN call for each paper."""
        mock_ai_client._generate_json.return_value = {"claims": []}
        
        progress_calls = []
        def on_progress(current, total, paper_id):
            progress_calls.append((current, total, paper_id))
        
        papers = [{"id": "a", "text": "a"}, {"id": "b", "text": "b"}]
        await orchestrator.batch_analyze_papers(papers, on_progress=on_progress)
        
        assert len(progress_calls) == 2
        assert progress_calls[0] == (1, 2, "a")
        assert progress_calls[1] == (2, 2, "b")
    
    @pytest.mark.asyncio
    async def test_should_handle_individual_failures(self, orchestrator, mock_ai_client):
        """GIVEN one paper fails, WHEN batch analyzing, THEN continue with others."""
        call_count = 0
        async def mock_generate(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise Exception("API Error")
            return {"claims": []}
        
        mock_ai_client._generate_json = mock_generate
        
        papers = [
            {"id": "ok1", "text": "Good"},
            {"id": "fail", "text": "Bad"},
            {"id": "ok2", "text": "Good"},
        ]
        
        results = await orchestrator.batch_analyze_papers(papers)
        
        assert len(results) == 3
        assert results[0]["status"] == "success"
        assert results[1]["status"] == "error"
        assert results[2]["status"] == "success"


# ========================================
# CITATION FORMATTING TESTS
# ========================================

class TestCitationFormatting:
    """GIVEN sources, WHEN formatting citations, THEN apply correct style."""
    
    @pytest.fixture
    def orchestrator(self):
        mock_client = MagicMock()
        with patch('src.core.paper_workflow.PaperWorkflowOrchestrator._init_paper_analyzer'):
            from src.core.paper_workflow import PaperWorkflowOrchestrator
            return PaperWorkflowOrchestrator(mock_client)
    
    def test_apa_single_author(self, orchestrator):
        """GIVEN single author, WHEN APA format, THEN format correctly."""
        sources = [{
            "title": "Test Paper",
            "authors": ["Smith, J."],
            "year": "2024",
            "url": "https://example.com"
        }]
        
        result = orchestrator.format_citations(sources, style="apa")
        
        assert len(result) == 1
        assert "Smith, J." in result[0]
        assert "(2024)" in result[0]
        assert "Test Paper" in result[0]
    
    def test_apa_two_authors(self, orchestrator):
        """GIVEN two authors, WHEN APA format, THEN use ampersand."""
        sources = [{"title": "Paper", "authors": ["Smith, J.", "Jones, K."], "year": "2024"}]
        
        result = orchestrator.format_citations(sources, style="apa")
        
        assert "Smith, J. & Jones, K." in result[0]
    
    def test_apa_many_authors(self, orchestrator):
        """GIVEN 3+ authors, WHEN APA format, THEN use Oxford comma."""
        sources = [{"title": "Paper", "authors": ["A", "B", "C"], "year": "2024"}]
        
        result = orchestrator.format_citations(sources, style="apa")
        
        assert ", & C" in result[0]
    
    def test_mla_format(self, orchestrator):
        """GIVEN source, WHEN MLA format, THEN quote title and use period."""
        sources = [{"title": "Test Paper", "authors": ["Smith, John"], "year": "2024"}]
        
        result = orchestrator.format_citations(sources, style="mla")
        
        assert '"Test Paper."' in result[0]
        assert "2024." in result[0]
    
    def test_chicago_format(self, orchestrator):
        """GIVEN source, WHEN Chicago format, THEN parenthesize year."""
        sources = [{"title": "Test Paper", "authors": ["Smith, John"], "year": "2024"}]
        
        result = orchestrator.format_citations(sources, style="chicago")
        
        assert "(2024)" in result[0]
    
    def test_unknown_style_defaults(self, orchestrator):
        """GIVEN unknown style, WHEN formatting, THEN use simple format."""
        sources = [{"title": "Paper", "authors": ["Smith"], "year": "2024"}]
        
        result = orchestrator.format_citations(sources, style="unknown")
        
        assert "Smith - Paper (2024)" in result[0]
    
    def test_missing_authors(self, orchestrator):
        """GIVEN no authors, WHEN APA format, THEN use 'Unknown Author'."""
        sources = [{"title": "Paper", "authors": [], "year": "2024"}]
        
        result = orchestrator.format_citations(sources, style="apa")
        
        assert "Unknown Author" in result[0]


# ========================================
# PDF EXTRACTION TESTS
# ========================================

class TestPdfExtraction:
    """GIVEN PDF file, WHEN extracting text, THEN return content."""
    
    @pytest.fixture
    def mock_pdf_processor(self):
        processor = MagicMock()
        processor.process_pdf = AsyncMock()
        return processor
    
    @pytest.fixture
    def orchestrator(self, mock_pdf_processor):
        mock_client = MagicMock()
        with patch('src.core.paper_workflow.PaperWorkflowOrchestrator._init_paper_analyzer'):
            from src.core.paper_workflow import PaperWorkflowOrchestrator
            return PaperWorkflowOrchestrator(mock_client, pdf_processor=mock_pdf_processor)
    
    @pytest.mark.asyncio
    async def test_should_extract_text_from_pdf(self, orchestrator, mock_pdf_processor):
        """GIVEN valid PDF, WHEN extracting, THEN return full text."""
        mock_source = MagicMock()
        mock_source._full_text = "Extracted paper content here."
        mock_pdf_processor.process_pdf.return_value = mock_source
        
        result = await orchestrator.extract_text_from_pdf("/path/to/paper.pdf")
        
        assert result == "Extracted paper content here."
        mock_pdf_processor.process_pdf.assert_called_once_with("/path/to/paper.pdf")
    
    @pytest.mark.asyncio
    async def test_should_return_empty_on_failure(self, orchestrator, mock_pdf_processor):
        """GIVEN PDF extraction fails, WHEN extracting, THEN return empty string."""
        mock_pdf_processor.process_pdf.return_value = None
        
        result = await orchestrator.extract_text_from_pdf("/bad/path.pdf")
        
        assert result == ""


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
