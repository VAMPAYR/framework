"""
E-S Framework: RAG (Retrieval-Augmented Generation) System

Provides vector-based retrieval of relevant knowledge for audits.

Based on the E-S framework by Albaraa Mesawi.
"""

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
import json
import numpy as np

from ..core.models import Source
from ..config import get_settings

logger = logging.getLogger(__name__)


class VectorStore:
    """
    Simple vector store using FAISS for similarity search.
    
    Stores document embeddings and enables semantic retrieval.
    """
    
    def __init__(self, store_path: Optional[str] = None):
        """
        Initialize the vector store.
        
        Args:
            store_path: Path to persist the vector store
        """
        self.settings = get_settings()
        self.store_path = Path(store_path or self.settings.vector_db_path)
        self.store_path.mkdir(parents=True, exist_ok=True)
        
        self.index = None
        self.documents: List[Dict[str, Any]] = []
        self.embedder = None
        
        self._initialize()
    
    def _initialize(self):
        """Initialize the embedder and load existing index."""
        try:
            from sentence_transformers import SentenceTransformer
            
            model_name = self.settings.embedding_model
            self.embedder = SentenceTransformer(model_name)
            logger.info(f"Loaded embedding model: {model_name}")
            
            # Load existing index if available
            self._load_index()
            
        except ImportError:
            logger.warning(
                "sentence-transformers not installed. "
                "RAG functionality will be limited."
            )
            self.embedder = None
    
    @property
    def is_available(self) -> bool:
        """Check if the vector store is available."""
        return self.embedder is not None
    
    def _load_index(self):
        """Load existing FAISS index from disk."""
        try:
            import faiss
            
            index_path = self.store_path / "index.faiss"
            docs_path = self.store_path / "documents.json"
            
            if index_path.exists() and docs_path.exists():
                self.index = faiss.read_index(str(index_path))
                with open(docs_path, "r") as f:
                    self.documents = json.load(f)
                logger.info(f"Loaded {len(self.documents)} documents from vector store")
        except ImportError:
            logger.warning("faiss not available, using simple similarity")
            self.index = None
        except Exception as e:
            logger.warning(f"Could not load vector store: {e}")
            self.index = None
    
    def _save_index(self):
        """Save FAISS index to disk."""
        try:
            import faiss
            
            if self.index is not None:
                index_path = self.store_path / "index.faiss"
                docs_path = self.store_path / "documents.json"
                
                faiss.write_index(self.index, str(index_path))
                with open(docs_path, "w") as f:
                    json.dump(self.documents, f)
                logger.info(f"Saved {len(self.documents)} documents to vector store")
        except Exception as e:
            logger.error(f"Could not save vector store: {e}")
    
    def add_documents(
        self,
        texts: List[str],
        sources: List[Source],
        metadata: Optional[List[Dict]] = None
    ):
        """
        Add documents to the vector store.
        
        Args:
            texts: List of text chunks to embed
            sources: Corresponding Source objects
            metadata: Optional additional metadata per chunk
        """
        if not self.is_available:
            logger.warning("Vector store not available")
            return
        
        if not texts:
            return
        
        # Create embeddings
        embeddings = self.embedder.encode(texts, show_progress_bar=False)
        embeddings = np.array(embeddings).astype('float32')
        
        try:
            import faiss
            
            # Initialize index if needed
            if self.index is None:
                dimension = embeddings.shape[1]
                self.index = faiss.IndexFlatIP(dimension)  # Inner product for cosine
                # Normalize for cosine similarity
                faiss.normalize_L2(embeddings)
            
            # Add to index
            faiss.normalize_L2(embeddings)
            self.index.add(embeddings)
            
        except ImportError:
            # Fallback: store embeddings in documents
            pass
        
        # Store document metadata
        for i, (text, source) in enumerate(zip(texts, sources)):
            doc = {
                "text": text,
                "source_id": source.id,
                "source_type": source.source_type,
                "source_title": source.title,
                "metadata": metadata[i] if metadata else {}
            }
            self.documents.append(doc)
        
        # Persist
        self._save_index()
    
    def search(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Tuple[str, float, Dict]]:
        """
        Search for similar documents.
        
        Args:
            query: Search query
            top_k: Number of results to return
        
        Returns:
            List of (text, score, metadata) tuples
        """
        if not self.is_available or not self.documents:
            return []
        
        # Embed query
        query_embedding = self.embedder.encode([query], show_progress_bar=False)
        query_embedding = np.array(query_embedding).astype('float32')
        
        try:
            import faiss
            
            if self.index is not None:
                faiss.normalize_L2(query_embedding)
                scores, indices = self.index.search(query_embedding, top_k)
                
                results = []
                for score, idx in zip(scores[0], indices[0]):
                    if idx < len(self.documents):
                        doc = self.documents[idx]
                        results.append((doc["text"], float(score), doc))
                return results
        except ImportError:
            pass
        
        return []


class RAGSystem:
    """
    Retrieval-Augmented Generation system for the E-S framework.
    
    Combines vector retrieval with LLM generation for enhanced accuracy.
    """
    
    def __init__(self, vector_store: Optional[VectorStore] = None):
        """
        Initialize the RAG system.
        
        Args:
            vector_store: Vector store instance (creates one if not provided)
        """
        self.vector_store = vector_store or VectorStore()
    
    @property
    def is_available(self) -> bool:
        """Check if RAG is available."""
        return self.vector_store.is_available
    
    def add_source(self, source: Source, text: str, chunk_size: int = 1000):
        """
        Add a source document to the RAG system.
        
        Args:
            source: Source metadata
            text: Full text content
            chunk_size: Size of text chunks
        """
        if not text:
            return
        
        # Chunk the text
        chunks = self._chunk_text(text, chunk_size)
        
        # Add to vector store (each chunk gets the same source)
        sources = [source] * len(chunks)
        self.vector_store.add_documents(chunks, sources)
    
    def _chunk_text(
        self,
        text: str,
        chunk_size: int = 1000,
        overlap: int = 200
    ) -> List[str]:
        """Split text into overlapping chunks."""
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            
            # Try to break at a natural boundary
            if end < len(text):
                # Look for paragraph break
                last_para = chunk.rfind("\n\n")
                if last_para > chunk_size // 2:
                    end = start + last_para
                    chunk = text[start:end]
                else:
                    # Look for sentence break
                    last_sentence = max(
                        chunk.rfind(". "),
                        chunk.rfind("? "),
                        chunk.rfind("! ")
                    )
                    if last_sentence > chunk_size // 2:
                        end = start + last_sentence + 1
                        chunk = text[start:end]
            
            chunks.append(chunk.strip())
            start = end - overlap
        
        return chunks
    
    def retrieve_context(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant context for a query.
        
        Args:
            query: The search query
            top_k: Number of chunks to retrieve
        
        Returns:
            List of context dictionaries with text and metadata
        """
        results = self.vector_store.search(query, top_k)
        
        context = []
        for text, score, doc in results:
            context.append({
                "text": text,
                "score": score,
                "source_title": doc.get("source_title", "Unknown"),
                "source_type": doc.get("source_type", "unknown"),
                "source_id": doc.get("source_id")
            })
        
        return context
    
    def build_augmented_prompt(
        self,
        query: str,
        base_prompt: str,
        top_k: int = 3
    ) -> str:
        """
        Build a prompt augmented with retrieved context.
        
        Args:
            query: User query
            base_prompt: The base prompt to augment
            top_k: Number of context chunks to include
        
        Returns:
            Augmented prompt with context
        """
        context = self.retrieve_context(query, top_k)
        
        if not context:
            return base_prompt
        
        context_text = "\n\n".join([
            f"[Source: {c['source_title']}]\n{c['text']}"
            for c in context
        ])
        
        augmented = f"""RELEVANT CONTEXT:
{context_text}

---

{base_prompt}"""
        
        return augmented
