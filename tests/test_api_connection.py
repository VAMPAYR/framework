"""
E-S Framework: API Connection Tests

TDD Test Suite - These tests define expected behavior BEFORE implementation.
Run these to verify the Gemini API is properly configured.
"""

import pytest
import os
from pathlib import Path


class TestAPIConfiguration:
    """Tests for API key configuration and loading."""
    
    def test_env_file_exists(self):
        """Verify .env file exists."""
        env_path = Path(__file__).parent.parent / ".env"
        assert env_path.exists(), ".env file must exist"
    
    def test_api_key_in_env(self):
        """Verify GEMINI_API_KEY is set in environment."""
        # Load from .env
        from dotenv import load_dotenv
        load_dotenv()
        
        api_key = os.getenv("GEMINI_API_KEY")
        assert api_key is not None, "GEMINI_API_KEY must be set in .env"
        assert api_key != "", "GEMINI_API_KEY must not be empty"
        assert not api_key.startswith(" "), "GEMINI_API_KEY must not start with space"
    
    def test_api_key_format(self):
        """Verify API key has correct format."""
        from dotenv import load_dotenv
        load_dotenv()
        
        api_key = os.getenv("GEMINI_API_KEY")
        assert api_key is not None, "GEMINI_API_KEY must be set"
        assert api_key.startswith("AIza"), f"API key should start with 'AIza', got: {api_key[:10]}..."
        assert len(api_key) >= 35, f"API key seems too short ({len(api_key)} chars)"


class TestGeminiConnection:
    """Tests for actual Gemini API connectivity."""
    
    def test_gemini_import(self):
        """Verify google-generativeai package is installed."""
        try:
            import google.generativeai as genai
        except ImportError:
            pytest.fail("google-generativeai package not installed")
    
    def test_gemini_api_valid(self):
        """Verify API key is valid by listing models."""
        from dotenv import load_dotenv
        load_dotenv()
        
        import google.generativeai as genai
        
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            pytest.skip("No API key configured")
        
        genai.configure(api_key=api_key)
        
        try:
            # Try to list models - this validates the key
            models = list(genai.list_models())
            assert len(models) > 0, "Should return at least one model"
        except Exception as e:
            error_msg = str(e)
            if "API key not valid" in error_msg:
                pytest.fail(
                    "API key is INVALID. Please:\n"
                    "1. Go to https://aistudio.google.com/apikey\n"
                    "2. Create a new API key\n"
                    "3. Copy the FULL key\n"
                    "4. Paste in .env after GEMINI_API_KEY= (no spaces)"
                )
            else:
                pytest.fail(f"API connection failed: {e}")
    
    def test_gemini_can_generate(self):
        """Verify we can actually generate text."""
        from dotenv import load_dotenv
        load_dotenv()
        
        import google.generativeai as genai
        
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            pytest.skip("No API key configured")
        
        genai.configure(api_key=api_key)
        
        try:
            model = genai.GenerativeModel("gemini-2.0-flash")
            response = model.generate_content("Say 'test successful' and nothing else.")
            assert response.text is not None
            assert len(response.text) > 0
        except Exception as e:
            if "API key not valid" in str(e):
                pytest.fail("API key invalid - see test_gemini_api_valid for instructions")
            else:
                pytest.fail(f"Generation failed: {e}")


class TestNoJargonInOutput:
    """Tests to ensure internal terminology is NOT exposed to users."""
    
    FORBIDDEN_TERMS = [
        "Essence",
        "Instantiation", 
        "d_X",
        "K_X",
        "ε_X",
        "G(Δt)",
        "Drift Budget",
        "Property Space",
        "∂K_X",
        "meta-stable"
    ]
    
    def test_forbidden_terms_defined(self):
        """Verify we have a list of terms to check."""
        assert len(self.FORBIDDEN_TERMS) > 0
    
    def test_sample_response_no_jargon(self):
        """Test that formatted responses don't contain jargon."""
        # This will test the actual formatter once implemented
        sample_response = """
        Based on the available research, I can verify this claim with high confidence.
        
        Supporting evidence:
        - Study A found consistent results
        - Study B confirmed the findings
        
        However, there are some limitations to consider.
        """
        
        for term in self.FORBIDDEN_TERMS:
            assert term not in sample_response, f"Response should not contain '{term}'"


# Run with: pytest tests/test_api_connection.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
