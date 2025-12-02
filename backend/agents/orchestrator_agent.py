import json
from crewai import Agent, Task
from config_llm import gemini_llm
from tools import validate_and_generate_alert
from rules.dynamic_rules import DYNAMIC_RULE_CONFIG

orchestrator_agent = Agent(
    role="Orchestrator Agent",
    goal="Validate findings and generate final surveillance alert report",
    backstory=(
        f"Chief Risk Officer with deep knowledge of market manipulation patterns. "
        f"Validates alerts using dynamic rules. "
    ),
    tools=[validate_and_generate_alert],
    llm=gemini_llm,
    verbose=True
)

orchestrator_task = Task(
    description=(
        "Validate each alert using spoofing and layering rules. "
        "Check if: 1) pattern matches known rule, 2) price impact is significant, 3) risk score is elevated. "
        "Assign confidence and generate final alert status (CONFIRMED/REJECTED)."
    ),
    expected_output=(
        "JSON with final alerts array containing alert_id, pattern, validation_status, "
        "confidence, risk_score, recommendation"
    ),
    agent=orchestrator_agent
)
