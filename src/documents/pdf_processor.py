"""
E-S Framework: PDF Processor

Converts PDFs to structured text/markdown for use in RAG.

Based on the E-S framework by Albaraa Mesawi.
"""

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
import hashlib
import re

from ..core.models import Source

logger = logging.getLogger(__name__)


class PDFProcessor:
    """
    Processes PDF documents for the E-S framework.
    
    Extracts text, detects structure, and converts to markdown.
    """
    
    def __init__(self, upload_dir: str = "./data/pdfs"):
        """
        Initialize the PDF processor.
        
        Args:
            upload_dir: Directory to store uploaded PDFs
        """
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
    
    async def process_pdf(
        self,
        file_path: str,
        extract_metadata: bool = True
    ) -> Optional[Source]:
        """
        Process a PDF file and extract its content.
        
        Args:
            file_path: Path to the PDF file
            extract_metadata: Whether to extract title, authors, etc.
        
        Returns:
            Source object with extracted content
        """
        path = Path(file_path)
        if not path.exists():
            logger.error(f"PDF not found: {file_path}")
            return None
        
        if not path.suffix.lower() == ".pdf":
            logger.error(f"Not a PDF file: {file_path}")
            return None
        
        try:
            # Try pdfplumber first (better for complex layouts)
            text, metadata = await self._extract_with_pdfplumber(path)
            
            if not text:
                # Fallback to PyPDF2
                text, metadata = await self._extract_with_pypdf2(path)
            
            if not text:
                logger.error(f"Could not extract text from: {file_path}")
                return None
            
            # Create source object
            source = Source(
                source_type="pdf",
                title=metadata.get("title", path.stem),
                authors=metadata.get("authors", []),
                content_snippet=text[:1000],  # First 1000 chars as snippet
                credibility_score=0.6  # Default for user-uploaded PDFs
            )
            
            # Store the full text as an attribute (not in Pydantic model)
            source._full_text = text
            
            return source
            
        except Exception as e:
            logger.error(f"Error processing PDF {file_path}: {e}")
            return None
    
    async def _extract_with_pdfplumber(
        self,
        path: Path
    ) -> tuple[str, Dict[str, Any]]:
        """Extract text using pdfplumber."""
        try:
            import pdfplumber
            
            text_parts = []
            metadata = {}
            
            with pdfplumber.open(path) as pdf:
                # Extract metadata
                if pdf.metadata:
                    metadata["title"] = pdf.metadata.get("Title", "")
                    author = pdf.metadata.get("Author", "")
                    if author:
                        metadata["authors"] = [a.strip() for a in author.split(",")]
                
                # Extract text from each page
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            
            return "\n\n".join(text_parts), metadata
            
        except ImportError:
            logger.warning("pdfplumber not available")
            return "", {}
        except Exception as e:
            logger.warning(f"pdfplumber extraction failed: {e}")
            return "", {}
    
    async def _extract_with_pypdf2(
        self,
        path: Path
    ) -> tuple[str, Dict[str, Any]]:
        """Extract text using PyPDF2."""
        try:
            from PyPDF2 import PdfReader
            
            text_parts = []
            metadata = {}
            
            reader = PdfReader(str(path))
            
            # Extract metadata
            if reader.metadata:
                metadata["title"] = reader.metadata.get("/Title", "")
                author = reader.metadata.get("/Author", "")
                if author:
                    metadata["authors"] = [a.strip() for a in author.split(",")]
            
            # Extract text from each page
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
            
            return "\n\n".join(text_parts), metadata
            
        except ImportError:
            logger.warning("PyPDF2 not available")
            return "", {}
        except Exception as e:
            logger.warning(f"PyPDF2 extraction failed: {e}")
            return "", {}
    
    def chunk_text(
        self,
        text: str,
        chunk_size: int = 500,  # Smaller chunks for better precision
        overlap: int = 100     # Reduced overlap
    ) -> List[str]:
        """
        Split text into overlapping chunks for embedding.
        
        Args:
            text: The full text to chunk
            chunk_size: Target size of each chunk
            overlap: Overlap between consecutive chunks
        
        Returns:
            List of text chunks
        """
        if not text:
            return []
        
        # Split by paragraphs first
        paragraphs = text.split("\n\n")
        
        chunks = []
        current_chunk = ""
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            if len(current_chunk) + len(para) <= chunk_size:
                current_chunk += "\n\n" + para if current_chunk else para
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                
                # Start new chunk with overlap from previous
                if chunks and overlap > 0:
                    last_chunk = chunks[-1]
                    overlap_text = last_chunk[-overlap:] if len(last_chunk) > overlap else last_chunk
                    current_chunk = overlap_text + "\n\n" + para
                else:
                    current_chunk = para
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks
    
    def text_to_markdown(self, text: str) -> str:
        """
        Convert extracted PDF text to basic markdown.
        
        Attempts to detect headings, lists, etc.
        """
        lines = text.split("\n")
        markdown_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                markdown_lines.append("")
                continue
            
            # Detect potential headings (all caps, short lines)
            if line.isupper() and len(line) < 100:
                markdown_lines.append(f"\n## {line.title()}\n")
            # Detect numbered lists
            elif re.match(r"^\d+\.\s", line):
                markdown_lines.append(line)
            # Detect bullet points
            elif line.startswith(("•", "-", "*")):
                markdown_lines.append(f"- {line[1:].strip()}")
            else:
                markdown_lines.append(line)
        
        return "\n".join(markdown_lines)
    
    def calculate_hash(self, file_path: str) -> str:
        """Calculate SHA256 hash of a file for deduplication."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest()
