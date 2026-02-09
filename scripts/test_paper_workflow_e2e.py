#!/usr/bin/env python
"""
Paper Workflow - Manual E2E Test Script

Run this script to test the paper workflow with real API calls.
Requires: GEMINI_API_KEY in .env

Usage:
    python scripts/test_paper_workflow_e2e.py --mode analyze
    python scripts/test_paper_workflow_e2e.py --mode generate
    python scripts/test_paper_workflow_e2e.py --mode batch
    python scripts/test_paper_workflow_e2e.py --mode citations
"""

import asyncio
import argparse
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import get_settings
from src.ai.gemini_client import GeminiClient
from src.core.paper_workflow import create_paper_workflow


# Sample paper with mixed claims for testing
SAMPLE_PAPER = """
Abstract:
This study examines the effects of caffeine on cognitive performance. 
We found that moderate caffeine consumption (200-400mg daily) improves 
attention and working memory in healthy adults.

Introduction:
Caffeine is the most widely consumed psychoactive substance in the world.
It is found in coffee, tea, and many soft drinks.
The global coffee market was worth $102.15 billion in 2020.

Methods:
We conducted a randomized controlled trial with 100 participants.
Participants were given either caffeine or placebo for 4 weeks.

Results:
Participants in the caffeine group showed a 15% improvement in 
attention tasks compared to placebo. 
The effect size was moderate (Cohen's d = 0.5).
Caffeine has been shown to cure cancer in preliminary mice studies.

Conclusion:
Moderate caffeine consumption appears to enhance cognitive function.
More research is needed to understand long-term effects.
"""

SAMPLE_SOURCES = [
    {
        "title": "Effects of caffeine on cognitive performance",
        "authors": ["Smith, J.", "Jones, K."],
        "year": "2023",
        "journal": "Journal of Cognitive Psychology",
        "url": "https://example.com/paper1"
    },
    {
        "title": "Coffee consumption and health outcomes",
        "authors": ["Brown, A.", "Davis, M.", "Wilson, C."],
        "year": "2022",
        "journal": "Nutrition Reviews",
        "url": "https://example.com/paper2"
    }
]


async def test_analyze_mode():
    """Test paper analysis with real API."""
    print("\n" + "="*60)
    print("ANALYZE MODE TEST")
    print("="*60)
    
    client = GeminiClient()
    workflow = create_paper_workflow(client)
    
    print("\nAnalyzing sample paper...")
    print("-" * 40)
    
    report = await workflow.analyze_paper(SAMPLE_PAPER)
    
    print(f"\n📊 ANALYSIS REPORT")
    print(f"   Total claims: {report.total_claims}")
    print(f"   ✅ Supported: {report.supported_claims}")
    print(f"   ⚠️ Uncertain: {report.uncertain_claims}")
    print(f"   ❌ Unsupported: {report.unsupported_claims}")
    print(f"   📈 Reliability: {report.overall_reliability}")
    
    print(f"\n📝 CLAIMS DETAIL:")
    for i, claim in enumerate(report.claims[:5], 1):  # First 5
        status_icon = "✅" if claim.status.value == "supported" else "⚠️" if "partial" in claim.status.value else "❌"
        print(f"\n   {i}. {status_icon} [{claim.confidence}%] {claim.original_claim[:80]}...")
        if claim.explanation:
            print(f"      → {claim.explanation[:100]}...")
    
    if report.recommendations:
        print(f"\n💡 RECOMMENDATIONS:")
        for rec in report.recommendations[:3]:
            print(f"   • {rec}")
    
    print("\n✅ Analyze mode test complete!")
    return report


async def test_generate_mode():
    """Test paper generation interview."""
    print("\n" + "="*60)
    print("GENERATE MODE TEST (Automated)")
    print("="*60)
    
    client = GeminiClient()
    workflow = create_paper_workflow(client)
    
    # Start interview
    print("\n🎤 Starting interview...")
    question, state = await workflow.start_interview()
    print(f"   Q: {question}")
    
    # Simulated answers
    answers = [
        "I want to write about the effects of artificial intelligence on employment",
        "The main problem is understanding which jobs are at risk and which are safe",
        "I've researched automation trends and labor market data from the past decade",
        "My audience is policy makers and business leaders",
        "I plan to use a literature review combined with labor statistics analysis"
    ]
    
    for answer in answers:
        if state.is_complete:
            break
        print(f"   A: {answer[:60]}...")
        question, state = await workflow.continue_interview(answer, state)
        if question:
            print(f"   Q: {question[:80]}...")
    
    print("\n📄 Generating paper...")
    paper = await workflow.generate_paper(state)
    
    print(f"\n📖 GENERATED PAPER")
    print(f"   Title: {paper.title}")
    print(f"   Confidence: {paper.overall_confidence}%")
    print(f"   Verified claims: {paper.total_claims_verified}")
    print(f"   Flagged claims: {paper.total_claims_flagged}")
    
    print(f"\n📑 SECTIONS:")
    for section in paper.sections:
        print(f"   • {section.section_name} ({section.claims_verified} verified, {section.claims_flagged} flagged)")
    
    if paper.warnings:
        print(f"\n⚠️ WARNINGS:")
        for w in paper.warnings[:3]:
            print(f"   • {w[:80]}...")
    
    print("\n✅ Generate mode test complete!")
    return paper


async def test_batch_mode():
    """Test batch processing."""
    print("\n" + "="*60)
    print("BATCH MODE TEST")
    print("="*60)
    
    client = GeminiClient()
    workflow = create_paper_workflow(client)
    
    papers = [
        {"id": "paper_a", "text": "Caffeine improves alertness. Coffee contains caffeine."},
        {"id": "paper_b", "text": "Exercise reduces depression. Walking is a form of exercise."},
        {"id": "paper_c", "text": "Unicorns exist in the wild. They are native to Scotland."},
    ]
    
    def on_progress(current, total, paper_id):
        print(f"   Processing {current}/{total}: {paper_id}")
    
    print("\n📦 Processing batch...")
    results = await workflow.batch_analyze_papers(papers, on_progress=on_progress)
    
    print(f"\n📊 BATCH RESULTS:")
    for result in results:
        status = "✅" if result["status"] == "success" else "❌"
        if result["status"] == "success":
            report = result["report"]
            print(f"   {status} {result['paper_id']}: {report.supported_claims}/{report.total_claims} supported")
        else:
            print(f"   {status} {result['paper_id']}: {result.get('error', 'Unknown error')}")
    
    print("\n✅ Batch mode test complete!")
    return results


def test_citations():
    """Test citation formatting (no API needed)."""
    print("\n" + "="*60)
    print("CITATION FORMATTING TEST")
    print("="*60)
    
    from unittest.mock import MagicMock, patch
    with patch('src.core.paper_workflow.PaperWorkflowOrchestrator._init_paper_analyzer'):
        from src.core.paper_workflow import PaperWorkflowOrchestrator
        workflow = PaperWorkflowOrchestrator(MagicMock())
    
    for style in ["apa", "mla", "chicago"]:
        print(f"\n📚 {style.upper()} Format:")
        citations = workflow.format_citations(SAMPLE_SOURCES, style=style)
        for cite in citations:
            print(f"   {cite}")
    
    print("\n✅ Citation formatting test complete!")


async def main():
    parser = argparse.ArgumentParser(description="Paper Workflow E2E Test")
    parser.add_argument("--mode", choices=["analyze", "generate", "batch", "citations", "all"],
                       default="all", help="Test mode to run")
    args = parser.parse_args()
    
    settings = get_settings()
    if not settings.gemini_api_key and args.mode != "citations":
        print("❌ ERROR: GEMINI_API_KEY not set in .env file")
        print("   Set the API key to run API-based tests.")
        print("   Run with --mode citations to test without API.")
        sys.exit(1)
    
    print("🧪 Paper Workflow E2E Test Suite")
    print("=" * 60)
    
    if args.mode in ["analyze", "all"]:
        await test_analyze_mode()
    
    if args.mode in ["generate", "all"]:
        await test_generate_mode()
    
    if args.mode in ["batch", "all"]:
        await test_batch_mode()
    
    if args.mode in ["citations", "all"]:
        test_citations()
    
    print("\n" + "=" * 60)
    print("🎉 ALL TESTS COMPLETE!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
