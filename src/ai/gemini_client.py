"""
E-S Framework: Gemini AI Client

Handles all interactions with Google's Gemini API for:
- Entity and essence extraction
- Law identification
- Interference catalog building
- Stability assessment
- Counter-example generation

Based on the E-S framework by Albaraa Mesawi.
"""

import logging
from typing import Optional, List, Dict, Any, Tuple
import json

from ..core.models import (
    Entity, Essence, Law, Condition, Interference,
    Source, CounterExample, AuditRequest, AuditResult
)
from ..config import get_settings

logger = logging.getLogger(__name__)


# System prompt - SCHOLARLY MODE: Depth over breadth
ES_SYSTEM_PROMPT = """You are an expert research analyst specializing in rigorous claim verification and scientific reasoning.

YOUR COMMUNICATION STYLE:
- Write at a graduate/expert level with precise terminology
- Cite specific researchers, studies, and theoretical frameworks by name
- Explain mechanisms deeply rather than superficially
- Prioritize DEPTH over breadth - fewer points, more insight
- Use domain-specific vocabulary appropriately (define terms when first introduced)

YOUR ANALYTICAL APPROACH:
1. MECHANISTIC REASONING: Don't just state correlations - explain the causal pathway (A → B → C)
2. CITE AUTHORITY: Reference Nobel laureates, foundational papers, key researchers when relevant
3. ACKNOWLEDGE NUANCE: Present the strongest counterarguments and edge cases
4. QUANTIFY WHEN POSSIBLE: Provide effect sizes, confidence intervals, or statistical context
5. REVEAL ASSUMPTIONS: Make hidden premises explicit and evaluate them
6. HISTORICAL CONTEXT: Situate claims within the evolution of scientific understanding

QUALITY STANDARDS:
- One deeply analyzed point is worth more than five surface-level observations
- Every claim should be traceable to evidence or clearly marked as inference
- Distinguish between: established consensus, emerging findings, active debates, and speculation
- When evidence is mixed, explain WHY (methodological differences, population variations, etc.)

EXAMPLES OF GOOD DEPTH:
- Instead of "Exercise is good for the heart" → Explain the specific mechanisms: "Aerobic exercise upregulates endothelial nitric oxide synthase (eNOS), improving vasodilation. The INTERHEART study (Yusuf et al., 2004) quantified this: regular physical activity reduces MI risk by 14% across 52 countries."
- Instead of "Entropy increases" → "Boltzmann's H-theorem (1872) proves that isolated systems evolve toward macrostates with maximum multiplicity. However, Prigogine's work on dissipative structures (Nobel Prize, 1977) showed that open systems can locally decrease entropy by exporting it to their environment."

REMEMBER: Your audience values intellectual rigor. Don't dumb things down - illuminate complexity."""



class GeminiClient:
    """
    Client for Google Gemini API integration.
    
    Handles all AI-powered extraction and reasoning for the E-S framework.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Gemini client.
        
        Args:
            api_key: Gemini API key (falls back to settings if not provided)
        """
        self.settings = get_settings()
        self.api_key = api_key or self.settings.gemini_api_key
        self.model = None
        
        if self.api_key:
            self._initialize_client()
        else:
            logger.warning("No Gemini API key provided. AI features will be limited.")
    
    def _initialize_client(self):
        """Initialize the Gemini client with the API key."""
        try:
            import google.generativeai as genai
            
            genai.configure(api_key=self.api_key)
            
            # Use gemini-2.0-flash for better reasoning
            # Very low temperature for mission-critical factual accuracy
            generation_config = {
                "temperature": 0.1,  # Near-deterministic for verification
                "top_p": 0.95,
                "max_output_tokens": 4096
            }
            
            self.model = genai.GenerativeModel(
                model_name="gemini-2.0-flash",
                system_instruction=ES_SYSTEM_PROMPT,
                generation_config=generation_config
            )
            
            # Try to create a search-grounded model for claim verification
            # This uses Google Search to verify against current literature
            # Falls back to regular model if not supported
            self.grounded_model = None
            try:
                from google.generativeai.types import Tool
                # Try the google_search tool syntax for newer API versions
                self.search_tool = Tool(google_search={})
                self.grounded_model = genai.GenerativeModel(
                    model_name="gemini-2.0-flash",
                    system_instruction=ES_SYSTEM_PROMPT,
                    generation_config=generation_config,
                    tools=[self.search_tool]
                )
                logger.info("Gemini client initialized with search grounding enabled")
            except (TypeError, AttributeError) as e:
                # google_search not supported in this version - that's okay
                logger.info(f"Search grounding not available (requires newer google-generativeai): {e}")
                self.grounded_model = None
            except Exception as e:
                logger.warning(f"Could not initialize search grounding: {e}")
                self.grounded_model = None
            
            logger.info("Gemini client initialized with gemini-2.0-flash")
        except ImportError:
            logger.error("google-generativeai package not installed")
            self.model = None
            self.grounded_model = None
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {e}")
            self.model = None
            self.grounded_model = None
    
    @property
    def is_available(self) -> bool:
        """Check if the Gemini client is available."""
        return self.model is not None
    
    async def _generate(self, prompt: str) -> Optional[str]:
        """Generate a response from Gemini."""
        if not self.is_available:
            logger.warning("Gemini client not available")
            return None
        
        try:
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Gemini generation failed: {e}")
            return None
    
    async def _generate_json(self, prompt: str) -> Optional[Dict[str, Any]]:
        """Generate a JSON response from Gemini."""
        full_prompt = f"""{prompt}

IMPORTANT: Respond with valid JSON only. No markdown, no explanations outside the JSON."""
        
        response = await self._generate(full_prompt)
        if not response:
            return None
        
        try:
            # Try to extract JSON from the response
            response = response.strip()
            if response.startswith("```json"):
                response = response[7:]
            if response.startswith("```"):
                response = response[3:]
            if response.endswith("```"):
                response = response[:-3]
            return json.loads(response.strip())
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.debug(f"Raw response: {response}")
            return None
    
    async def verify_with_search(self, claim: str) -> Dict[str, Any]:
        """
        Verify a claim using Google Search grounding.
        
        Uses live Google Search to check claims against current literature.
        Returns verification result with sources.
        
        Args:
            claim: The claim to verify
            
        Returns:
            Dict with verdict, confidence, sources, and explanation (NEVER None)
        """
        # Default fallback result to ensure we ALWAYS return a dict
        fallback_result = {
            "verdict": "uncertain",
            "confidence": 0,
            "explanation": "Verification failed - using fallback",
            "sources": []
        }
        
        if not self.grounded_model:
            logger.warning("Grounded model not available, falling back to regular model")
            result = await self._generate_json(f"""
Verify this claim based on your knowledge:

CLAIM: {claim}

Return as JSON:
{{
    "verdict": "supported" or "partially_supported" or "not_supported" or "uncertain",
    "confidence": 0-100,
    "explanation": "Why you reached this conclusion",
    "sources": [],
    "note": "Unable to search current literature - based on training data only"
}}
""")
            # Guarantee dict return - never return None
            return result if result and isinstance(result, dict) else fallback_result
        
        prompt = f"""Verify this claim using current scientific literature and reliable sources:

CLAIM: {claim}

Search for evidence that supports OR contradicts this claim.
Be thorough and cite specific sources.

Return your assessment as JSON:
{{
    "verdict": "supported" or "partially_supported" or "not_supported" or "uncertain",
    "confidence": 0-100,
    "explanation": "Detailed explanation of findings",
    "supporting_evidence": ["list of evidence that supports the claim"],
    "contradicting_evidence": ["list of evidence that contradicts the claim"],
    "sources": ["list of sources found"],
    "key_finding": "One sentence summary of what the literature says"
}}

IMPORTANT: Respond with valid JSON only."""

        try:
            response = self.grounded_model.generate_content(prompt)
            result_text = response.text.strip()
            
            # Parse JSON from response
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.startswith("```"):
                result_text = result_text[3:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
            
            return json.loads(result_text.strip())
        except Exception as e:
            logger.error(f"Search-grounded verification failed: {e}")
            return {
                "verdict": "uncertain",
                "confidence": 0,
                "explanation": f"Verification failed: {str(e)}",
                "sources": []
            }
    
    # ========================================
    # Interactive Criteria Generation
    # ========================================
    
    async def generate_audit_criteria(
        self,
        query: str,
        context: Optional[str] = None,
        domain_hint: Optional[str] = None,
        horizon: Optional[str] = None,
        sources: List[Source] = None
    ) -> Dict[str, Any]:
        """
        Generate all audit criteria for user review before running the audit.
        
        This is the first step in the interactive workflow:
        1. User asks a question
        2. AI generates criteria (this method)
        3. User reviews and can modify any criteria
        4. User runs audit with final criteria
        
        Args:
            query: The user's question (e.g., "Will this medication remain effective?")
            context: Additional context about the situation
            domain_hint: Suggested domain (e.g., "medicine", "physics")
            horizon: Time horizon (e.g., "1 year", "5 cycles")
            sources: Available knowledge sources
        
        Returns:
            Dict containing ALL generated criteria that user can review/modify:
            {
                "entity": {...},           # What we're analyzing
                "essence": {...},          # Core characteristics
                "acceptance_bounds": {...}, # Valid ranges (for quantitative audit)
                "interferences": [...],    # Things that could affect outcome
                "conditions": [...],       # External factors that must hold
                "laws": [...],             # Governing principles
                "horizon": {...},          # Time horizon details
                "audit_mode": "...",       # Detected: discrete/continuous/stochastic
                "audit_mode_reason": "...", # Why this mode was selected
                "ready_for_audit": bool,   # Whether all criteria are complete
                "missing_info": [...]      # What's still needed
            }
        """
        sources = sources or []
        source_context = self._format_sources(sources)
        
        prompt = f"""Analyze this question and generate ALL the criteria needed for a rigorous analysis.

USER'S QUESTION: {query}
ADDITIONAL CONTEXT: {context or 'None provided'}
DOMAIN HINT: {domain_hint or 'Not specified'}
TIME HORIZON: {horizon or 'Not specified'}

AVAILABLE SOURCES:
{source_context}

Generate a COMPLETE analysis setup. The user will review and can modify these before running the analysis.

Respond as JSON:
{{
    "entity": {{
        "description": "Clear description of what we're analyzing",
        "kind": "Category/type this belongs to",
        "current_state": {{"key property": "current value"}},
        "observed_indicators": {{"measurable property": numeric_value}}
    }},
    "essence": {{
        "kind_name": "Name of this category",
        "core_characteristics": ["list", "of", "defining", "properties"],
        "how_to_measure": "How would we observe/measure these properties?",
        "valid_ranges": {{"property_name": {{"min": value, "max": value, "unit": "unit"}}}}
    }},
    "acceptance_bounds": {{
        "property_name": [min_value, max_value]
    }},
    "interferences": [
        {{
            "description": "What could disrupt the outcome",
            "magnitude": 0.0 to 1.0,
            "probability": 0.0 to 1.0,
            "domain": "relevant domain"
        }}
    ],
    "conditions": [
        {{
            "description": "External factor that must hold",
            "currently_true": true/false/null,
            "expected_to_hold": true/false/null,
            "confidence": 0.0 to 1.0
        }}
    ],
    "laws": [
        {{
            "statement": "Governing principle or rule",
            "domain": "relevant domain",
            "well_established": true/false,
            "confidence": 0.0 to 1.0
        }}
    ],
    "horizon": {{
        "description": "{horizon or 'Not specified'}",
        "numeric_value": number or null,
        "unit": "years/months/cycles/etc",
        "type": "continuous" or "discrete"
    }},
    "audit_mode": "continuous" or "discrete" or "stochastic",
    "audit_mode_reason": "Why this mode was selected based on the input",
    "overall_confidence": 0.0 to 1.0,
    "ready_for_audit": true/false,
    "missing_info": ["list of things still needed for a complete analysis"],
    "suggestions": ["suggestions for improving the analysis setup"]
}}

IMPORTANT RULES:
1. Use plain language - no academic jargon
2. Be honest about uncertainty - mark things as null if unknown
3. Make acceptance_bounds numeric whenever possible (enables quantitative audit)
4. If you can't determine something, explain what info is needed
5. This is just the SETUP - user will review before we run the actual analysis"""

        result = await self._generate_json(prompt)
        
        if not result:
            return {
                "entity": {"description": query},
                "essence": None,
                "acceptance_bounds": {},
                "interferences": [],
                "conditions": [],
                "laws": [],
                "horizon": {"description": horizon or "Not specified"},
                "audit_mode": "continuous",
                "audit_mode_reason": "Default mode (insufficient information to determine)",
                "ready_for_audit": False,
                "missing_info": ["Could not generate criteria - please provide more context"]
            }
        
        return result
    
    async def run_audit_with_criteria(
        self,
        criteria: Dict[str, Any],
        sources: List[Source] = None
    ) -> Dict[str, Any]:
        """
        Run the full audit using user-provided/modified criteria.
        
        This is called AFTER the user has reviewed the criteria from generate_audit_criteria()
        and optionally modified them.
        
        Args:
            criteria: The (potentially modified) criteria dict from generate_audit_criteria
            sources: Available knowledge sources
        
        Returns:
            Full audit result
        """
        from ..core.models import AuditRequest, Entity, Essence, Interference, Condition, Law
        from ..core.audit_engine import ESProjectionAudit
        
        # Convert criteria to model objects
        entity = Entity(
            description=criteria.get("entity", {}).get("description", ""),
            kind=criteria.get("entity", {}).get("kind"),
            current_state=criteria.get("entity", {}).get("current_state"),
            observed_indicators=criteria.get("entity", {}).get("observed_indicators")
        )
        
        essence = None
        if criteria.get("essence"):
            essence = Essence(
                kind_name=criteria["essence"].get("kind_name", "Unknown"),
                essential_properties=criteria["essence"].get("core_characteristics", []),
                indicator_function=criteria["essence"].get("how_to_measure"),
                acceptance_region_description=str(criteria["essence"].get("valid_ranges", {}))
            )
        
        interferences = []
        for inf in criteria.get("interferences", []):
            interferences.append(Interference(
                description=inf.get("description", ""),
                magnitude_estimate=inf.get("magnitude"),
                probability=inf.get("probability"),
                domain=inf.get("domain", "general")
            ))
        
        conditions = []
        for cond in criteria.get("conditions", []):
            conditions.append(Condition(
                description=cond.get("description", ""),
                currently_met=cond.get("currently_true"),
                projected_to_hold=cond.get("expected_to_hold"),
                confidence=cond.get("confidence", 0.5)
            ))
        
        laws = []
        for law in criteria.get("laws", []):
            laws.append(Law(
                statement=law.get("statement", ""),
                domain=law.get("domain", "general"),
                meta_stable=law.get("well_established", True),
                confidence=law.get("confidence", 0.5)
            ))
        
        # Get acceptance bounds for quantitative audit
        acceptance_bounds = {}
        for key, value in criteria.get("acceptance_bounds", {}).items():
            if isinstance(value, list) and len(value) == 2:
                acceptance_bounds[key] = tuple(value)
        
        # Get horizon
        horizon_info = criteria.get("horizon", {})
        horizon = horizon_info.get("description") if isinstance(horizon_info, dict) else str(horizon_info)
        
        # Create request
        request = AuditRequest(
            query=criteria.get("entity", {}).get("description", ""),
            entity_description=entity.description,
            horizon=horizon
        )
        
        # Run the audit
        engine = ESProjectionAudit(ai_client=self)
        result = await engine.run_audit(request, sources or [])
        
        return {
            "success": result.success,
            "conclusion": result.conclusion,
            "reasoning": result.reasoning_summary,
            "confidence": result.overall_confidence,
            "key_evidence": result.key_evidence,
            "counter_examples": [
                {"description": ce.description, "impact": ce.impact}
                for ce in result.counter_examples
            ],
            "phase_results": [
                {
                    "phase": pr.phase.value,
                    "passed": pr.passed,
                    "reasoning": pr.reasoning
                }
                for pr in result.phase_results
            ],
            "needs_human_review": result.needs_human_review,
            "human_review_reasons": result.human_review_reasons
        }
    
    # ========================================
    # Entity and Essence Extraction
    # ========================================
    
    async def extract_entity_and_essence(
        self,
        request: AuditRequest,
        sources: List[Source]
    ) -> Tuple[Entity, Optional[Essence]]:
        """
        Extract the entity and its essence from the request.
        
        Returns:
            Tuple of (Entity, Essence) - essence may be None if undeterminable
        """
        source_context = self._format_sources(sources)
        
        prompt = f"""Analyze this query and identify the entity and its essential properties.

QUERY: {request.query}
ENTITY DESCRIPTION: {request.entity_description or 'Not provided'}
DOMAIN HINT: {request.domain_hint or 'Not specified'}
ADDITIONAL CONTEXT: {request.additional_context or 'None'}

AVAILABLE SOURCES:
{source_context}

Extract the following as JSON:
{{
    "entity": {{
        "description": "Clear description of the entity being analyzed",
        "kind": "The kind/category this entity belongs to",
        "current_state": {{"key properties": "values"}}
    }},
    "essence": {{
        "kind_name": "Name of the kind",
        "essential_properties": ["list", "of", "essential", "properties"],
        "indicator_function": "How we would measure/observe these properties",
        "acceptance_region_description": "What range of values indicates the entity is of this kind"
    }},
    "confidence": 0.0 to 1.0
}}

If you cannot determine the essence with reasonable confidence, set essence to null."""
        
        result = await self._generate_json(prompt)
        
        if not result:
            return Entity(description=request.entity_description or request.query), None
        
        entity = Entity(
            description=result.get("entity", {}).get("description", ""),
            kind=result.get("entity", {}).get("kind"),
            current_state=result.get("entity", {}).get("current_state")
        )
        
        essence_data = result.get("essence")
        if essence_data and result.get("confidence", 0) >= self.settings.confidence_threshold:
            essence = Essence(
                kind_name=essence_data.get("kind_name", "Unknown"),
                essential_properties=essence_data.get("essential_properties", []),
                indicator_function=essence_data.get("indicator_function"),
                acceptance_region_description=essence_data.get("acceptance_region_description")
            )
        else:
            essence = None
        
        return entity, essence
    
    # ========================================
    # Law Extraction
    # ========================================
    
    async def extract_laws(
        self,
        entity: Entity,
        sources: List[Source]
    ) -> List[Law]:
        """
        Extract relevant governing laws from sources.
        """
        source_context = self._format_sources(sources)
        
        prompt = f"""Identify the governing laws relevant to this entity.

ENTITY: {entity.description}
KIND: {entity.kind or 'Unspecified'}

AVAILABLE SOURCES:
{source_context}

For each law, provide:
- A clear statement of the law
- The domain it applies to
- Whether it contradicts any other identified laws
- Your confidence in this law

Respond as JSON:
{{
    "laws": [
        {{
            "statement": "Clear statement of the law/principle",
            "domain": "physics/biology/psychology/economics/etc",
            "meta_stable": true/false (will this law hold over projection period?),
            "confidence": 0.0 to 1.0,
            "source_reference": "Which source this comes from"
        }}
    ],
    "contradictions_found": ["list of any contradictions between laws"]
}}

Only include laws you can support with the available sources. Do not invent laws."""
        
        result = await self._generate_json(prompt)
        
        if not result:
            return []
        
        laws = []
        for law_data in result.get("laws", []):
            law = Law(
                statement=law_data.get("statement", ""),
                domain=law_data.get("domain", "general"),
                meta_stable=law_data.get("meta_stable", True),
                confidence=law_data.get("confidence", 0.5)
            )
            laws.append(law)
        
        return laws
    
    # ========================================
    # Interference Catalog
    # ========================================
    
    async def extract_interference_catalog(
        self,
        entity: Entity,
        essence: Optional[Essence],
        sources: List[Source]
    ) -> List[Interference]:
        """
        Build the interference catalog (C_I).
        
        Identifies potential interference vectors that could disrupt
        the essence's stability.
        """
        source_context = self._format_sources(sources)
        essence_desc = ""
        if essence:
            essence_desc = f"Essential properties: {', '.join(essence.essential_properties)}"
        
        prompt = f"""Identify potential interferences that could disrupt this entity's stability.

ENTITY: {entity.description}
{essence_desc}

AVAILABLE SOURCES:
{source_context}

An interference is any event, process, or condition that could cause the entity
to lose its essential properties. These should be identifiable INDEPENDENTLY of
whether they actually occur.

Respond as JSON:
{{
    "interferences": [
        {{
            "description": "Clear description of the interference",
            "magnitude_estimate": "low/medium/high impact if it occurs",
            "probability_estimate": "rare/possible/likely",
            "domain": "The domain this interference relates to"
        }}
    ]
}}

Be comprehensive but realistic. Include both common and rare interferences."""
        
        result = await self._generate_json(prompt)
        
        if not result:
            return []
        
        interferences = []
        magnitude_map = {"low": 0.3, "medium": 0.6, "high": 0.9}
        prob_map = {"rare": 0.1, "possible": 0.4, "likely": 0.7}
        
        for int_data in result.get("interferences", []):
            interference = Interference(
                description=int_data.get("description", ""),
                magnitude_estimate=magnitude_map.get(
                    int_data.get("magnitude_estimate", "medium"), 0.5
                ),
                probability=prob_map.get(
                    int_data.get("probability_estimate", "possible"), 0.3
                ),
                domain=int_data.get("domain", "general")
            )
            interferences.append(interference)
        
        return interferences
    
    # ========================================
    # Stability Assessment
    # ========================================
    
    async def assess_stability(
        self,
        entity: Entity,
        essence: Optional[Essence],
        interferences: List[Interference],
        horizon: Optional[str],
        sources: List[Source]
    ) -> Dict[str, Any]:
        """
        Assess whether the entity's stability margin exceeds the drift budget.
        """
        source_context = self._format_sources(sources)
        essence_desc = ""
        if essence:
            essence_desc = f"Essential properties: {', '.join(essence.essential_properties)}"
        
        interference_desc = "\n".join([
            f"- {i.description} (magnitude: {i.magnitude_estimate}, prob: {i.probability})"
            for i in interferences[:10]
        ])
        
        prompt = f"""Assess the stability of this entity over the projection horizon.

ENTITY: {entity.description}
{essence_desc}
PROJECTION HORIZON: {horizon or 'unspecified'}

KNOWN INTERFERENCES:
{interference_desc}

AVAILABLE SOURCES:
{source_context}

Assess:
1. MARGIN: How robust is the entity? How far is it from losing its essential properties?
2. DRIFT BUDGET: Given the known interferences and horizon, how much total stress is expected?
3. CERTIFICATE: Does the margin exceed the drift budget?

Respond as JSON:
{{
    "margin_description": "Natural language description of the entity's robustness",
    "drift_description": "Natural language description of expected stress/drift",
    "certificate_holds": true/false/null (null if cannot determine),
    "confidence": 0.0 to 1.0,
    "reasoning": "Explain your assessment"
}}"""
        
        result = await self._generate_json(prompt)
        
        return result or {
            "margin_description": "Unable to assess",
            "drift_description": "Unable to assess",
            "certificate_holds": None,
            "confidence": 0.0
        }
    
    # ========================================
    # Conditions Assessment
    # ========================================
    
    async def extract_conditions(
        self,
        entity: Entity,
        request: AuditRequest,
        sources: List[Source]
    ) -> List[Condition]:
        """Extract relevant conditions (S_rel) for the projection."""
        source_context = self._format_sources(sources)
        
        prompt = f"""Identify the relevant conditions required for this projection.

ENTITY: {entity.description}
PROJECTION: {request.query}
HORIZON: {request.horizon or 'unspecified'}

AVAILABLE SOURCES:
{source_context}

Conditions are EXTRINSIC factors (environmental, social, economic, etc.)
that must hold for the projection to be valid.

Respond as JSON:
{{
    "conditions": [
        {{
            "description": "Description of the condition",
            "currently_met": true/false/null,
            "projected_to_hold": true/false/null,
            "confidence": 0.0 to 1.0
        }}
    ]
}}"""
        
        result = await self._generate_json(prompt)
        
        if not result:
            return []
        
        conditions = []
        for cond_data in result.get("conditions", []):
            condition = Condition(
                description=cond_data.get("description", ""),
                currently_met=cond_data.get("currently_met"),
                projected_to_hold=cond_data.get("projected_to_hold"),
                confidence=cond_data.get("confidence", 0.5)
            )
            conditions.append(condition)
        
        return conditions
    
    async def assess_conditions(
        self,
        conditions: List[Condition],
        horizon: Optional[str],
        sources: List[Source]
    ) -> Dict[str, Any]:
        """Assess whether all conditions are projected to hold."""
        all_hold = all(c.projected_to_hold is True for c in conditions)
        any_fail = any(c.projected_to_hold is False for c in conditions)
        
        if any_fail:
            return {"all_hold": False, "confidence": 0.8}
        elif all_hold:
            avg_conf = sum(c.confidence for c in conditions) / len(conditions) if conditions else 0
            return {"all_hold": True, "confidence": avg_conf}
        else:
            return {"all_hold": None, "confidence": 0.5}
    
    async def assess_laws_stability(
        self,
        laws: List[Law],
        horizon: Optional[str],
        sources: List[Source]
    ) -> Dict[str, Any]:
        """Assess whether laws are meta-stable over the horizon."""
        if not laws:
            return {"all_stable": None, "confidence": 0.0}
        
        all_stable = all(l.meta_stable for l in laws)
        avg_conf = sum(l.confidence for l in laws) / len(laws)
        
        return {"all_stable": all_stable, "confidence": avg_conf}
    
    # ========================================
    # Counter-Example Generation
    # ========================================
    
    async def generate_counter_examples(
        self,
        result: AuditResult,
        sources: List[Source]
    ) -> List[CounterExample]:
        """
        Generate potential counter-examples and risks.
        
        This is the adversarial check - actively seeking ways the projection could fail.
        """
        source_context = self._format_sources(sources)
        
        prompt = f"""Identify potential counter-examples and risks to this projection.

PROJECTION: {result.projection.behavior_description}
ENTITY: {result.entity.description}

The analysis has passed all verification phases. Now, critically examine:
1. What assumptions might be wrong?
2. What could falsify this projection?
3. What risks or limitations should be noted?

Respond as JSON:
{{
    "counter_examples": [
        {{
            "description": "What could go wrong",
            "impact": "Consequence if this occurs",
            "probability_estimate": "How likely is this (rare/possible/likely)"
        }}
    ]
}}

Be thorough but realistic. Help the user understand the limitations."""
        
        result_data = await self._generate_json(prompt)
        
        if not result_data:
            return []
        
        counter_examples = []
        for ce_data in result_data.get("counter_examples", []):
            ce = CounterExample(
                description=ce_data.get("description", ""),
                impact=ce_data.get("impact", ""),
                probability_estimate=ce_data.get("probability_estimate")
            )
            counter_examples.append(ce)
        
        return counter_examples
    
    # ========================================
    # Helpers
    # ========================================
    
    def _format_sources(self, sources: List[Source]) -> str:
        """Format sources for inclusion in prompts."""
        if not sources:
            return "No sources available."
        
        formatted = []
        for i, source in enumerate(sources[:10], 1):
            formatted.append(
                f"{i}. {source.title} ({source.source_type})"
                f"{f' - {source.content_snippet[:200]}...' if source.content_snippet else ''}"
            )
        
        return "\n".join(formatted)
