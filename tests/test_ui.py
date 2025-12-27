"""
E-S Framework: UI Tests

Tests to ensure the UI has no internal jargon and follows design requirements.
"""

import pytest
import os
from pathlib import Path


class TestNoJargonInUI:
    """Tests to ensure internal jargon is not exposed in UI."""
    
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
        "meta-stable",
        "S_rel",
        "C_I"
    ]
    
    def test_html_no_jargon(self):
        """Test that HTML template doesn't contain jargon."""
        html_path = Path(__file__).parent.parent / "src" / "ui" / "templates" / "index.html"
        content = html_path.read_text(encoding='utf-8')
        
        for term in self.FORBIDDEN_TERMS:
            assert term not in content, f"HTML should not contain '{term}'"
    
    def test_js_translateGap_exists(self):
        """Test that JS has jargon translation function."""
        js_path = Path(__file__).parent.parent / "src" / "ui" / "static" / "js" / "app.js"
        content = js_path.read_text(encoding='utf-8')
        
        assert "translateGap" in content, "JS should have translateGap function"
        assert "Essence Undefined" in content, "JS should translate 'Essence Undefined'"
    
    def test_user_facing_labels_plain(self):
        """Test that user-facing labels are in plain language."""
        html_path = Path(__file__).parent.parent / "src" / "ui" / "templates" / "index.html"
        content = html_path.read_text(encoding='utf-8')
        
        # Should have plain language
        assert "Knowledge Verification" in content or "Verify" in content
        assert "evidence" in content.lower() or "uncertain" in content.lower()


class TestMinimalDesign:
    """Tests for minimal, professional UI design."""
    
    def test_css_no_gradients(self):
        """Test that CSS doesn't have gradient backgrounds."""
        css_path = Path(__file__).parent.parent / "src" / "ui" / "static" / "css" / "style.css"
        content = css_path.read_text(encoding='utf-8')
        
        # Should not have flashy gradients
        gradient_count = content.count("linear-gradient") + content.count("radial-gradient")
        assert gradient_count < 3, f"CSS has too many gradients ({gradient_count})"
    
    def test_html_no_sidebar(self):
        """Test that HTML doesn't have a persistent sidebar."""
        html_path = Path(__file__).parent.parent / "src" / "ui" / "templates" / "index.html"
        content = html_path.read_text(encoding='utf-8')
        
        assert "sidebar" not in content.lower(), "HTML should not have sidebar"
    
    def test_css_uses_subdued_colors(self):
        """Test that CSS uses professional, subdued colors."""
        css_path = Path(__file__).parent.parent / "src" / "ui" / "static" / "css" / "style.css"
        content = css_path.read_text(encoding='utf-8')
        
        # Should have white/light background option
        assert "#ffffff" in content or "#fff" in content or "white" in content
        
        # Should not have neon/flashy colors
        neon_colors = ["#ff00", "#00ff", "cyan", "magenta", "lime"]
        for color in neon_colors:
            assert color not in content.lower(), f"CSS should not contain flashy color '{color}'"


class TestAccessibility:
    """Basic accessibility tests."""
    
    def test_html_has_lang(self):
        """Test that HTML has language attribute."""
        html_path = Path(__file__).parent.parent / "src" / "ui" / "templates" / "index.html"
        content = html_path.read_text(encoding='utf-8')
        
        assert 'lang="en"' in content or "lang='en'" in content
    
    def test_html_has_viewport(self):
        """Test that HTML has viewport meta tag."""
        html_path = Path(__file__).parent.parent / "src" / "ui" / "templates" / "index.html"
        content = html_path.read_text(encoding='utf-8')
        
        assert "viewport" in content


# Run with: pytest tests/test_ui.py -v
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
