"""
E-S Framework: Gherkin Feature Specifications

User stories and acceptance criteria in Gherkin format.
These define WHAT the system should do before we implement HOW.
"""

# ============================================
# EPIC 1: KNOWLEDGE VERIFICATION
# ============================================

FEATURE_KNOWLEDGE_VERIFICATION = """
Feature: Knowledge Verification
  As a user seeking reliable information
  I want the system to verify claims against evidence
  So that I can trust the conclusions are not hallucinated

  Background:
    Given the system has access to academic literature APIs
    And the system is configured with a valid API key

  Scenario: Verify a well-supported claim
    Given I submit the claim "Regular exercise improves cardiovascular health"
    When the system analyzes the claim
    Then it should find supporting academic sources
    And return a confidence level above 70%
    And cite at least 2 supporting studies
    And the response should be in plain English

  Scenario: Claim with insufficient evidence
    Given I submit a claim about an obscure topic with no research
    When the system cannot find supporting evidence
    Then it should clearly state "I cannot verify this claim"
    And explain what type of evidence would be needed
    And NOT make up an answer
    And NOT show internal terminology

  Scenario: Contradictory evidence
    Given I submit a claim with mixed research results
    When the system finds both supporting and contradicting studies
    Then it should present both sides fairly
    And explain the uncertainty
    And suggest why results may differ

  Scenario Outline: No jargon in responses
    Given the system generates a response
    Then the response should NOT contain "<term>"
    
    Examples:
      | term           |
      | Essence        |
      | Instantiation  |
      | Laws           |
      | d_X            |
      | K_X            |
      | G(Δt)          |
"""

# ============================================
# EPIC 2: USER INTERFACE
# ============================================

FEATURE_USER_INTERFACE = """
Feature: Clean Professional Interface
  As a user
  I want a simple, professional interface
  So that I can focus on research, not flashy design

  Scenario: Minimal design on page load
    Given I open the application
    Then I should see a clean, minimal interface
    And the background should be a solid color (no gradients)
    And there should be no sidebar
    And the focus should be on a single input area

  Scenario: Professional color scheme
    Given I view the application
    Then the colors should be professional and subdued
    And there should be no bright accent gradients
    And text should be easily readable

  Scenario: Clear response formatting
    Given I receive a response from the system
    Then it should be formatted clearly
    And use simple headers if needed
    And present evidence in an organized way
    And be easy to read on desktop and mobile
"""

# ============================================
# EPIC 3: SCIENTIFIC METHOD COMPLEMENT
# ============================================

FEATURE_SCIENTIFIC_METHOD = """
Feature: Scientific Method Integration
  As a researcher
  I want the system to complement rigorous inquiry
  So that I can evaluate claims systematically

  Scenario: Evaluate a hypothesis
    Given I submit a hypothesis to evaluate
    When the system processes my request
    Then it should identify evidence FOR the hypothesis
    And identify evidence AGAINST the hypothesis
    And assess the overall strength of support
    And suggest what would strengthen the hypothesis

  Scenario: Identify research gaps
    Given I ask about an under-researched topic
    When the system identifies limited evidence
    Then it should clearly articulate what is unknown
    And propose specific research questions
    And explain the importance of filling these gaps

  Scenario: Prevent hallucination
    Given I ask a question the system cannot answer
    When there is insufficient evidence
    Then the system should admit uncertainty
    And NOT fabricate information
    And guide me toward finding real answers
"""

# ============================================
# ACCEPTANCE CRITERIA
# ============================================

ACCEPTANCE_CRITERIA = {
    "no_jargon": [
        "Responses contain no E-S internal terminology",
        "All technical concepts translated to plain English",
        "Users can understand output without reading the paper"
    ],
    "minimal_ui": [
        "No gradient backgrounds",
        "No persistent sidebar",
        "Single-column focused layout",
        "Professional subdued colors"
    ],
    "honest_uncertainty": [
        "System admits when it cannot verify",
        "Never fabricates evidence",
        "Clearly states confidence levels"
    ],
    "evidence_based": [
        "All claims backed by citations",
        "Sources are retrievable",
        "Contradictions acknowledged"
    ]
}
