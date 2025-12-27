"""
E-S Framework: Request Classifier

Classifies user requests to determine the appropriate processing mode.
"""

from typing import Literal
import re


RequestType = Literal["hypothesis", "claim", "projection", "question", "unknown"]


def classify_request(query: str) -> RequestType:
    """
    Classify a user request to determine how to process it.
    
    Types:
    - hypothesis: A testable statement to evaluate (e.g., "X causes Y")
    - claim: A factual assertion to verify
    - projection: A prediction about future state
    - question: An open inquiry
    """
    query_lower = query.lower().strip()
    
    # Projection patterns (future-oriented)
    projection_patterns = [
        r"will .+ (remain|stay|continue|be|last)",
        r"can we expect",
        r"over the next \d+",
        r"in \d+ (years?|months?|weeks?|days?)",
        r"for the next",
        r"going forward"
    ]
    
    for pattern in projection_patterns:
        if re.search(pattern, query_lower):
            return "projection"
    
    # Hypothesis/claim patterns
    hypothesis_patterns = [
        r"^(is|does|do|can|are|has|have) .+\?$",  # Yes/no questions
        r"(effective|efficient|better|worse|cause|affect|impact|influence)",
        r"(proven|evidence|research shows|studies show)",
    ]
    
    for pattern in hypothesis_patterns:
        if re.search(pattern, query_lower):
            return "hypothesis"
    
    # Direct claims (statements without question marks)
    if not query.strip().endswith("?"):
        # Statements are treated as claims to verify
        return "claim"
    
    # Default to question
    return "question"


def extract_hypothesis_components(query: str) -> dict:
    """
    Extract components of a hypothesis for structured evaluation.
    
    Returns:
        dict with:
        - subject: What is being studied
        - predicate: What is claimed about it
        - conditions: Any stated conditions
    """
    # Simple extraction - Gemini will do deeper analysis
    return {
        "subject": None,
        "predicate": None,  
        "conditions": [],
        "raw_query": query
    }
