"""
E-S Framework: Academic Literature API Clients

Clients for Semantic Scholar and Consensus APIs to retrieve
academic literature for building the knowledge base.

Based on the E-S framework by Albaraa Mesawi.
"""

import logging
import aiohttp
from typing import Optional, List, Dict, Any
from abc import ABC, abstractmethod

from ..core.models import Source
from ..config import get_settings

logger = logging.getLogger(__name__)


class AcademicAPIClient(ABC):
    """Abstract base class for academic API clients."""
    
    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> List[Source]:
        """Search for academic papers."""
        pass
    
    @abstractmethod
    async def get_paper_details(self, paper_id: str) -> Optional[Source]:
        """Get details for a specific paper."""
        pass


class SemanticScholarClient(AcademicAPIClient):
    """
    Client for Semantic Scholar API.
    
    Provides access to academic papers and citations.
    Free tier available with rate limits.
    
    API Docs: https://api.semanticscholar.org/
    """
    
    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    
    def __init__(self, api_key: Optional[str] = None):
        self.settings = get_settings()
        self.api_key = api_key or self.settings.semantic_scholar_api_key
        self.headers = {}
        if self.api_key:
            self.headers["x-api-key"] = self.api_key
    
    async def search(
        self,
        query: str,
        limit: int = 10,
        fields: List[str] = None
    ) -> List[Source]:
        """
        Search for papers on Semantic Scholar.
        
        Args:
            query: Search query
            limit: Maximum number of results
            fields: Fields to include in response
        
        Returns:
            List of Source objects representing papers
        """
        if fields is None:
            fields = ["title", "authors", "year", "citationCount", "abstract", "url"]
        
        url = f"{self.BASE_URL}/paper/search"
        params = {
            "query": query,
            "limit": limit,
            "fields": ",".join(fields)
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, headers=self.headers
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        return self._parse_papers(data.get("data", []))
                    else:
                        logger.warning(
                            f"Semantic Scholar search failed: {response.status}"
                        )
                        return []
        except Exception as e:
            logger.error(f"Semantic Scholar API error: {e}")
            return []
    
    async def get_paper_details(self, paper_id: str) -> Optional[Source]:
        """Get details for a specific paper by ID."""
        url = f"{self.BASE_URL}/paper/{paper_id}"
        fields = ["title", "authors", "year", "citationCount", "abstract", "url"]
        params = {"fields": ",".join(fields)}
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, params=params, headers=self.headers
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        papers = self._parse_papers([data])
                        return papers[0] if papers else None
                    else:
                        return None
        except Exception as e:
            logger.error(f"Semantic Scholar API error: {e}")
            return None
    
    def _parse_papers(self, papers: List[Dict]) -> List[Source]:
        """Parse Semantic Scholar API response into Source objects."""
        sources = []
        for paper in papers:
            authors = [a.get("name", "") for a in paper.get("authors", [])]
            source = Source(
                source_type="semantic_scholar",
                title=paper.get("title", "Unknown"),
                authors=authors,
                url=paper.get("url"),
                citation_count=paper.get("citationCount"),
                year=paper.get("year"),
                content_snippet=paper.get("abstract"),
                credibility_score=self._calculate_credibility(paper)
            )
            sources.append(source)
        return sources
    
    def _calculate_credibility(self, paper: Dict) -> float:
        """Calculate a credibility score based on citations and recency."""
        citations = paper.get("citationCount", 0) or 0
        year = paper.get("year")
        
        # Base score from citations (log scale)
        import math
        citation_score = min(math.log10(citations + 1) / 4, 1.0)  # Max at 10k citations
        
        # Recency bonus (papers from last 5 years get a boost)
        recency_score = 0.0
        if year:
            from datetime import datetime
            current_year = datetime.now().year
            age = current_year - year
            if age <= 5:
                recency_score = 0.2 * (1 - age / 5)
        
        return min(0.5 + citation_score * 0.3 + recency_score, 1.0)


class ConsensusClient(AcademicAPIClient):
    """
    Client for Consensus API.
    
    Consensus provides AI-powered academic search with synthesized answers.
    Requires API key.
    
    API Docs: https://consensus.app/docs/api/
    """
    
    BASE_URL = "https://api.consensus.app/v1"
    
    def __init__(self, api_key: Optional[str] = None):
        self.settings = get_settings()
        self.api_key = api_key or self.settings.consensus_api_key
        self.headers = {}
        if self.api_key:
            self.headers["Authorization"] = f"Bearer {self.api_key}"
    
    @property
    def is_available(self) -> bool:
        """Check if Consensus API is available (has API key)."""
        return bool(self.api_key)
    
    async def search(
        self,
        query: str,
        limit: int = 10
    ) -> List[Source]:
        """
        Search for papers on Consensus.
        
        Note: Consensus API format may vary - this is a placeholder
        implementation based on expected API structure.
        """
        if not self.is_available:
            logger.warning("Consensus API key not configured")
            return []
        
        url = f"{self.BASE_URL}/search"
        payload = {
            "query": query,
            "limit": limit
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload, headers=self.headers
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        return self._parse_results(data)
                    else:
                        logger.warning(
                            f"Consensus search failed: {response.status}"
                        )
                        return []
        except Exception as e:
            logger.error(f"Consensus API error: {e}")
            return []
    
    async def get_paper_details(self, paper_id: str) -> Optional[Source]:
        """Get details for a specific paper."""
        # Placeholder - implement based on actual Consensus API
        return None
    
    def _parse_results(self, data: Dict) -> List[Source]:
        """Parse Consensus API response into Source objects."""
        sources = []
        
        # The actual structure depends on Consensus API response format
        papers = data.get("papers", data.get("results", []))
        
        for paper in papers:
            source = Source(
                source_type="consensus",
                title=paper.get("title", "Unknown"),
                authors=paper.get("authors", []),
                url=paper.get("url"),
                content_snippet=paper.get("abstract", paper.get("summary")),
                credibility_score=0.7  # Consensus pre-filters for quality
            )
            sources.append(source)
        
        return sources


class AcademicSearcher:
    """
    Unified interface for searching across multiple academic APIs.
    
    Combines results from Semantic Scholar and Consensus.
    Includes AI-powered relevance filtering.
    """
    
    def __init__(self, ai_client=None):
        self.semantic_scholar = SemanticScholarClient()
        self.consensus = ConsensusClient()
        self.ai_client = ai_client
    
    async def search(
        self,
        query: str,
        limit_per_source: int = 5
    ) -> List[Source]:
        """
        Search across all available academic APIs.
        
        Returns combined and deduplicated results.
        """
        all_sources = []
        
        # Search Semantic Scholar (always available, even without key)
        ss_results = await self.semantic_scholar.search(query, limit_per_source)
        all_sources.extend(ss_results)
        
        # Search Consensus if available
        if self.consensus.is_available:
            consensus_results = await self.consensus.search(query, limit_per_source)
            all_sources.extend(consensus_results)
        
        # Deduplicate by title (simple approach)
        seen_titles = set()
        unique_sources = []
        for source in all_sources:
            title_lower = source.title.lower()
            if title_lower not in seen_titles:
                seen_titles.add(title_lower)
                unique_sources.append(source)
        
        # Sort by credibility
        unique_sources.sort(key=lambda s: s.credibility_score, reverse=True)
        
        return unique_sources
    
    async def search_and_filter(
        self,
        claim: str,
        limit_per_source: int = 10
    ) -> List[Source]:
        """
        Search for sources and filter by AI-judged relevance to the claim.
        
        Uses AI to extract optimal search keywords, then filters results.
        """
        # Use AI to extract better search keywords
        search_query = await self._extract_search_query(claim)
        
        # Get initial results with optimized query
        sources = await self.search(search_query, limit_per_source)
        
        # Filter by relevance if AI client available
        if self.ai_client and self.ai_client.is_available and sources:
            sources = await self.filter_by_relevance(claim, sources)
        
        return sources
    
    async def _extract_search_query(self, claim: str) -> str:
        """Extract optimal academic search keywords from a claim."""
        if not self.ai_client or not self.ai_client.is_available:
            return claim
        
        prompt = f"""Extract the most effective academic search query for this claim.

CLAIM: {claim}

Your task: Create a search query optimized for academic databases like Semantic Scholar.

Rules:
1. Focus on technical/medical terms, not conversational language
2. Include the core scientific concepts (e.g., "saturated fatty acids", "cardiovascular disease", "atherosclerosis")
3. NO question words (is, does, can, etc.)
4. NO articles (a, an, the)
5. Include key mechanisms or outcomes if relevant

Examples:
- "Does exercise help depression?" → "exercise physical activity depression treatment RCT meta-analysis"
- "Is coffee bad for your heart?" → "coffee caffeine cardiovascular disease heart health epidemiology"
- "Can vitamin D cure COVID?" → "vitamin D deficiency COVID-19 treatment clinical trial"

Return ONLY the search query, no explanation."""

        try:
            result = await self.ai_client._generate(prompt)
            if result:
                query = result.strip().replace('"', '').replace('\n', ' ')[:200]
                logger.info(f"Extracted search query: '{query}' from claim: '{claim[:50]}...'")
                return query
        except Exception as e:
            logger.warning(f"Query extraction failed: {e}")
        
        return claim  # Fallback to original claim
    
    async def filter_by_relevance(
        self,
        claim: str,
        sources: List[Source]
    ) -> List[Source]:
        """
        Use AI to dynamically filter sources by relevance to the claim.
        
        Uses strict filtering criteria - better to return fewer highly-relevant
        papers than many weakly-related ones.
        """
        if not sources or not self.ai_client:
            return sources
        
        # Format sources for AI evaluation
        papers_text = "\n".join([
            f"{i}. \"{s.title}\" ({s.year or 'unknown year'}) - {s.content_snippet[:200] if s.content_snippet else 'No abstract'}..."
            for i, s in enumerate(sources)
        ])
        
        prompt = f"""You are a STRICT academic relevance filter. Your job is to identify ONLY papers that DIRECTLY address the specific claim.

CLAIM: {claim}

PAPERS:
{papers_text}

STRICT INCLUSION CRITERIA - a paper is relevant ONLY if it:
✓ Studies the EXACT phenomenon/relationship in the claim
✓ Provides direct evidence (for or against) about this specific topic
✓ Is a meta-analysis, systematic review, or RCT on this exact topic
✓ Explains mechanisms directly relevant to this claim

AUTOMATIC REJECTION - exclude papers that:
✗ Study a DIFFERENT phenomenon that happens to share keywords
✗ Are about food processing, manufacturing, or product development (unless the claim is specifically about that)
✗ Focus on methodology without findings relevant to this claim
✗ Study animals when the claim is about humans (unless mechanism studies)
✗ Are tangentially related but don't directly address the claim

EXAMPLES OF TANGENTIAL PAPERS TO REJECT:
- "Tomato peels as fat replacer" for a claim about cardiovascular disease
- "Cooking methods affecting fat content" for a claim about health effects
- "Consumer preferences for low-fat products" for a biological claim

Return JSON:
{{"relevant_indices": [0, 2], "reasoning": "Paper 1 excluded because it studies X not Y..."}}

Be AGGRESSIVE in filtering. If in doubt, EXCLUDE. It's better to return 2 highly-relevant papers than 10 weakly-related ones."""

        try:
            result = await self.ai_client._generate_json(prompt)
            if result and "relevant_indices" in result:
                relevant_indices = result["relevant_indices"]
                filtered = [sources[i] for i in relevant_indices if i < len(sources)]
                logger.info(f"Filtered {len(sources)} sources to {len(filtered)} relevant ones: {result.get('reasoning', '')}")
                # If AI found some relevant papers, use them
                # If AI was too aggressive (0 results), fall back to top 3 by credibility
                if filtered:
                    return filtered
                else:
                    logger.warning("AI filter too aggressive, falling back to top 3 by credibility")
                    return sources[:3]
        except Exception as e:
            logger.warning(f"Relevance filtering failed: {e}")
        
        # On complete failure, return top 3 rather than nothing
        return sources[:3]
    
    async def search_for_laws(
        self,
        domain: str,
        entity_description: str,
        limit: int = 10
    ) -> List[Source]:
        """
        Search specifically for laws and principles in a domain.
        """
        query = f"{domain} laws principles mechanisms {entity_description}"
        return await self.search(query, limit_per_source=limit // 2)
    
    async def search_for_counter_examples(
        self,
        claim: str,
        limit: int = 5
    ) -> List[Source]:
        """
        Search for potential counter-examples to a claim.
        """
        query = f"limitations critique exceptions {claim}"
        return await self.search(query, limit_per_source=limit)
