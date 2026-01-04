"""
E-S Framework: Data Models

Pydantic models for the Essentialist-Stability Projection Audit framework.
These define the structure for entities, essences, laws, and audit results.

Based on the E-S framework by Albaraa Mesawi.
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from pydantic import BaseModel, Field
import uuid


class AuditPhase(str, Enum):
    """The 5 phases of the E-S Projection Audit (Algorithm 1)."""
    INSTANTIATION = "instantiation"
    STABILITY = "stability"
    CONDITIONS = "conditions"
    LAWS = "laws"
    DEDUCTION = "deduction"


class FailureCode(str, Enum):
    """Diagnostic failure codes from Algorithm 1."""
    INSTANTIATION_FAILURE = "instantiation_failure"
    STABILITY_UNWARRANTED = "stability_unwarranted"
    CONDITIONS_FAILURE = "conditions_failure"
    LAWS_UNSTABLE = "laws_unstable"
    INSUFFICIENT_DATA = "insufficient_data"  # Added: for GIGO prevention


class ConfidenceLevel(str, Enum):
    """Confidence levels for extracted information."""
    HIGH = "high"        # 80%+ confidence
    MEDIUM = "medium"    # 60-79% confidence
    LOW = "low"          # Below 60% - triggers human review
    UNKNOWN = "unknown"


# ============================================
# Core E-S Framework Models
# ============================================

class Source(BaseModel):
    """A source of knowledge (PDF, academic paper, API result)."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_type: str  # "pdf", "semantic_scholar", "consensus", "user_input"
    title: str
    authors: Optional[List[str]] = None
    url: Optional[str] = None
    citation_count: Optional[int] = None
    year: Optional[int] = None
    credibility_score: float = Field(ge=0.0, le=1.0, default=0.5)
    content_snippet: Optional[str] = None


class Law(BaseModel):
    """
    A nomological law (ℒ) governing the domain.
    
    Laws are the governing principles that determine how the essence
    produces behavior under relevant conditions.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    statement: str  # Natural language statement of the law
    domain: str  # Domain applicability (e.g., "physics", "psychology", "economics")
    sources: List[Source] = []
    confidence: float = Field(ge=0.0, le=1.0)
    meta_stable: bool = True  # Is this law expected to hold over the projection horizon?
    contradicted_by: Optional[List[str]] = None  # IDs of contradicting laws


class Condition(BaseModel):
    """
    A relevant condition (S_rel) required for the projection.
    
    These are the extrinsic environmental factors that must hold
    for the behavior to follow from the essence.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str
    currently_met: Optional[bool] = None
    projected_to_hold: Optional[bool] = None
    confidence: float = Field(ge=0.0, le=1.0)
    sources: List[Source] = []


class Interference(BaseModel):
    """
    An interference vector from the catalog (C_I).
    
    Under the Independent Process Interpretation (IPI), interferences
    are characterized independently of whether they actually occur.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str
    magnitude_estimate: Optional[float] = None  # Estimated impact magnitude
    probability: Optional[float] = None  # Estimated probability of occurrence
    sources: List[Source] = []
    domain: str


class Essence(BaseModel):
    """
    The essence (εX) of a kind.
    
    The set of properties hypothesized to be causally necessary
    for kind-membership and responsible for stability under ℒ.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    kind_name: str
    essential_properties: List[str]
    indicator_function: Optional[str] = None  # How we measure F(t)
    acceptance_region_description: Optional[str] = None  # Description of K_X


class Entity(BaseModel):
    """
    An entity (x) being evaluated.
    
    The specific instance about which we're making a projection.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str
    kind: Optional[str] = None
    current_state: Optional[Dict[str, Any]] = None  # z(x,t) - underlying state
    observed_indicators: Optional[Dict[str, Any]] = None  # F(t) - measured indicators


class Projection(BaseModel):
    """
    The projection being evaluated: B(x, t⊕Δt).
    
    The behavior or state we're predicting will hold at the future time.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    behavior_description: str  # Natural language description
    horizon_description: str  # e.g., "12 months", "10 years", "1000 cycles"
    horizon_value: Optional[float] = None
    horizon_unit: Optional[str] = None


# ============================================
# Audit Phase Results
# ============================================

class PhaseResult(BaseModel):
    """Result of a single audit phase."""
    phase: AuditPhase
    passed: bool
    failure_code: Optional[FailureCode] = None
    reasoning: str  # Natural language explanation
    evidence: List[Source] = []
    confidence: float = Field(ge=0.0, le=1.0)
    needs_human_review: bool = False


class StabilityMetrics(BaseModel):
    """
    Quantitative stability metrics (when available).
    
    margin (d_X): Distance from current state to failure boundary
    drift_budget (G): Maximum cumulative displacement over horizon
    """
    margin: Optional[float] = None
    margin_description: Optional[str] = None
    drift_budget: Optional[float] = None
    drift_budget_description: Optional[str] = None
    certificate_holds: Optional[bool] = None  # d_X > G


class CounterExample(BaseModel):
    """A potential counter-example or risk to the projection."""
    description: str
    impact: str  # What would happen if this occurred
    probability_estimate: Optional[str] = None
    sources: List[Source] = []


# ============================================
# Full Audit Result
# ============================================

class AuditResult(BaseModel):
    """
    Complete result of an E-S Projection Audit.
    
    This is the full output including all phase results,
    the final verdict, and supporting evidence.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Input summary
    entity: Entity
    projection: Projection
    
    # Extracted knowledge
    laws: List[Law] = []
    conditions: List[Condition] = []
    interference_catalog: List[Interference] = []
    
    # Phase results
    phase_results: List[PhaseResult] = []
    
    # Stability metrics (if quantitative audit was possible)
    stability_metrics: Optional[StabilityMetrics] = None
    
    # Final verdict
    success: bool = False
    failure_code: Optional[FailureCode] = None
    
    # Natural language output (user-facing)
    conclusion: str = ""  # Plain English conclusion
    reasoning_summary: str = ""  # How we arrived at this conclusion
    key_evidence: List[str] = []  # Bullet points of supporting evidence
    counter_examples: List[CounterExample] = []  # Risks and limitations
    
    # Confidence and quality
    overall_confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    needs_human_review: bool = False
    human_review_reasons: List[str] = []
    
    # Iteration tracking
    iteration_count: int = 1
    previous_audit_id: Optional[str] = None  # If this is a refinement


class AuditRequest(BaseModel):
    """User's request for an audit."""
    query: str  # Natural language question
    entity_description: Optional[str] = None
    domain_hint: Optional[str] = None
    horizon: Optional[str] = None  # e.g., "1 year", "10 years"
    additional_context: Optional[str] = None
