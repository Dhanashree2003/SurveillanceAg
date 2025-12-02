"""
Main Full System - Complete Surveillance Workflow
==================================================

Orchestrates all agents in sequence:
1. Monitor Agent - Detects patterns
2. Evidence Collector Agent - Collects evidence
3. Liquidity Analysis Agent - Analyzes market impact (parallel tasks)
4. Orchestrator Agent - Validates and generates report + feedback

Simple, clean execution.
"""

from crewai import Crew
from agents.monitor_agent2 import monitor_agent_v2, data_loading_task, detection_task
from agents.evidence_collector_agent import evidence_collector_agent, evidence_collection_task
from agents.liquidity_analysis_agent import (
    liquidity_analysis_agent,
    quantitative_analysis_task,
    raw_data_analysis_task,
    liquidity_report_synthesis_task
)
from agents.orchestrator_agent_enhanced import (
    orchestrator_agent,
    evidence_validation_task,
    alert_report_generation_task,
    feedback_generation_task
)


def _normalize_for_inputs(value):
    """Convert a Crew kickoff result (or any object) into a JSON-serializable
    python value acceptable to Crew.kickoff inputs.

    Allowed types for Crew inputs are: str, int, float, bool, dict, list.
    If the value is a CrewOutput-like object, try common attributes then
    fall back to string.
    """
    # Fast path
    if isinstance(value, (str, int, float, bool, dict, list)):
        return value

    # Try common container attributes that libs expose
    for attr in ("outputs", "output", "result", "data"):
        if hasattr(value, attr):
            try:
                v = getattr(value, attr)
                if isinstance(v, (str, int, float, bool, dict, list)):
                    return v
            except Exception:
                pass

    # Try to coerce via JSON if string-like
    try:
        s = str(value)
        import json
        try:
            return json.loads(s)
        except Exception:
            return s
    except Exception:
        return repr(value)


def run_full_surveillance_workflow():
    """
    Execute complete surveillance workflow in sequence.
    
    Flow:
    1. Monitor Agent: Load data + Detect patterns
    2. Evidence Collector: Collect evidence for flagged orders
    3. Liquidity Analysis: Quantitative + Raw analysis (parallel) + Synthesis
    4. Orchestrator: Validate + Report + Feedback
    """
    
    print("\n" + "="*80)
    print("MARKET SURVEILLANCE SYSTEM - FULL WORKFLOW")
    print("="*80)
    
    # ========================================================================
    # STEP 1: MONITOR AGENT - DETECT PATTERNS
    # ========================================================================
    print("\n[1/4] MONITOR AGENT - Pattern Detection")
    print("-" * 80)
    
    monitor_crew = Crew(
        agents=[monitor_agent_v2],
        tasks=[data_loading_task, detection_task],
        verbose=False,
    )
    
    monitor_result = monitor_crew.kickoff()
    print(f"✅ Monitor Agent detection complete")
    print(f"   Result preview: {str(monitor_result)[:200]}...")
    
    # ========================================================================
    # STEP 2: EVIDENCE COLLECTOR - COLLECT EVIDENCE
    # ========================================================================
    print("\n[2/4] EVIDENCE COLLECTOR AGENT - Evidence Collection")
    print("-" * 80)
    
    evidence_crew = Crew(
        agents=[evidence_collector_agent],
        tasks=[evidence_collection_task],
        verbose=False,
    )
    
    evidence_result = evidence_crew.kickoff(
        inputs={
            "monitor_findings": _normalize_for_inputs(monitor_result)
        }
    )
    print(f"✅ Evidence collection complete")
    print(f"   Result preview: {str(evidence_result)[:200]}...")
    
    # ========================================================================
    # STEP 3: LIQUIDITY ANALYSIS - ANALYZE MARKET IMPACT
    # ========================================================================
    print("\n[3/4] LIQUIDITY ANALYSIS AGENT - Market Impact Analysis")
    print("-" * 80)
    print("   Running 2 parallel tasks:")
    print("   - Task 1: Quantitative analysis (with tools)")
    print("   - Task 2: Raw data analysis (reasoning only)")
    print("   Then combining results in synthesis task...")
    
    liquidity_crew = Crew(
        agents=[liquidity_analysis_agent],
        tasks=[
            quantitative_analysis_task,
            raw_data_analysis_task,
            liquidity_report_synthesis_task
        ],
        verbose=False,
    )
    
    liquidity_result = liquidity_crew.kickoff(
        inputs={
            "evidence": _normalize_for_inputs(evidence_result)
        }
    )
    print(f"✅ Liquidity analysis complete")
    print(f"   Result preview: {str(liquidity_result)[:200]}...")
    
    # ========================================================================
    # STEP 4: ORCHESTRATOR - VALIDATE & REPORT & FEEDBACK
    # ========================================================================
    print("\n[4/4] ORCHESTRATOR AGENT - Validation & Reporting")
    print("-" * 80)
    print("   Running 3 tasks:")
    print("   - Task 1: Evidence validation against rulebook")
    print("   - Task 2: Alert report generation")
    print("   - Task 3: Feedback generation for Monitor Agent")
    
    orchestrator_crew = Crew(
        agents=[orchestrator_agent],
        tasks=[
            evidence_validation_task,
            alert_report_generation_task,
            feedback_generation_task
        ],
        verbose=False,
    )
    
    orchestrator_result = orchestrator_crew.kickoff(
        inputs={
            "monitor_findings": _normalize_for_inputs(monitor_result),
            "evidence": _normalize_for_inputs(evidence_result),
            "liquidity_analysis": _normalize_for_inputs(liquidity_result)
        }
    )
    print(f"✅ Orchestrator analysis complete")
    print(f"   Result preview: {str(orchestrator_result)[:200]}...")
    
    # ========================================================================
    # FINAL RESULTS
    # ========================================================================
    print("\n" + "="*80)
    print("✅ WORKFLOW COMPLETE")
    print("="*80)
    
    print("\n📊 FINAL OUTPUTS:")
    print(f"  - Monitor Findings: {type(monitor_result)}")
    print(f"  - Evidence Data: {type(evidence_result)}")
    print(f"  - Liquidity Report: {type(liquidity_result)}")
    print(f"  - Final Report & Feedback: {type(orchestrator_result)}")
    
    print("\n📋 FULL ORCHESTRATOR OUTPUT:")
    print(orchestrator_result)
    
    return {
        "monitor": monitor_result,
        "evidence": evidence_result,
        "liquidity": liquidity_result,
        "orchestrator": orchestrator_result
    }


if __name__ == "__main__":
    results = run_full_surveillance_workflow()
