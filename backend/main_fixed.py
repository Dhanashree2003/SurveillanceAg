"""
main_fixed.py (split runner)

This file is now a small runner that imports agents/tasks from the
`agents` package and executes the Crew workflow. The heavy lifting lives
in modules under `tools/` and `agents/`.
"""

import json
import os
from crewai import Crew

# Import agent and task instances from agents package
from agents.monitor_agent import monitor_agent, monitor_task
from agents.evidence_agent import evidence_collector_agent, evidence_task
from agents.liquidity_agent import liquidity_agent, liquidity_task
from agents.orchestrator_agent import orchestrator_agent, orchestrator_task


def run_surveillance_crew() -> dict:
    crew = Crew(
        agents=[monitor_agent, evidence_collector_agent, liquidity_agent, orchestrator_agent],
        tasks=[monitor_task, evidence_task, liquidity_task, orchestrator_task],
        verbose=True
    )

    result = crew.kickoff()
    return {
        "status": "complete",
        "workflow_result": str(result),
        "timestamp": os.popen('date').read().strip()
    }


if __name__ == "__main__":
    print("=" * 100)
    print("MARKET SURVEILLANCE SYSTEM - MULTI-AGENT WORKFLOW (SPLIT MODULES)")
    print("=" * 100)

    try:
        result = run_surveillance_crew()
        print("\n" + "=" * 100)
        print("SURVEILLANCE COMPLETE")
        print("=" * 100)
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
