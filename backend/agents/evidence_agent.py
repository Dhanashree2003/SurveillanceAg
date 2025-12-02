import json
from crewai import Agent, Task
from config_llm import gemini_llm
from tools import collect_evidence_from_flagged_window

evidence_collector_agent = Agent(
    role="Evidence Collector Agent",
    goal="Extract detailed raw event data for flagged time windows - ONLY flagged rows, not entire dataset",
    backstory=(
        "Forensic analyst. Collects complete order information for ONLY the suspicious indices flagged by monitor. "
        "Does NOT extract all window events, only the flagged ones."
    ),
    tools=[collect_evidence_from_flagged_window],
    llm=gemini_llm,
    verbose=True
)

evidence_task = Task(
    description=(
        "Take the flagged windows from the Monitor Agent. "
        "Extract complete raw event data ONLY for the flagged suspicious indices. "
        "Do NOT extract entire dataset - only rows at suspicious_indices. "
        "Return structured evidence report for each flagged window."
    ),
    expected_output=(
        "JSON with evidence_report array containing window_id, pattern, "
        "flagged_events (only suspicious rows), and alerts"
    ),
    agent=evidence_collector_agent
)
