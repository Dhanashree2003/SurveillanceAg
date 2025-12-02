import json
from crewai import Agent, Task
from config_llm import gemini_llm
from tools import calculate_price_impact

liquidity_agent = Agent(
    role="Liquidity Agent",
    goal="Calculate market impact of suspicious activity using quantitative analysis",
    backstory=(
        "Quantitative analyst. Calculates VWAP, bid-ask spread changes, and price impact metrics "
        "to determine if suspicious orders caused significant market disruption."
    ),
    tools=[calculate_price_impact],
    llm=gemini_llm,
    verbose=True
)

liquidity_task = Task(
    description=(
        "Take the evidence report. For each flagged window, calculate: "
        "1) VWAP before and after suspicious activity "
        "2) Bid-ask spread changes "
        "3) Price impact percentage "
        "4) Risk score based on market disruption "
        "Use flagged events to compute actual metrics."
    ),
    expected_output=(
        "JSON with impact_analysis array containing VWAP, price_impact_pct, "
        "spread changes, is_significant flag, and risk_score"
    ),
    agent=liquidity_agent
)
