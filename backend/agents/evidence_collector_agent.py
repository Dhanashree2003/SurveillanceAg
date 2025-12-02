"""
Evidence Collector Agent
========================

Collects and analyzes raw order data for flagged pattern.
Single task: Receives flagged orders, analyzes significance, 
determines if data is sufficient.

Pure prompt-based reasoning - NO TOOLS.
"""

from crewai import Agent, Task
from config_llm import gemini_llm

# ============================================================================
# EVIDENCE COLLECTOR AGENT
# ============================================================================

evidence_collector_agent = Agent(
    role="Evidence Collector",
    goal="Collect and analyze raw order data for flagged manipulation patterns. Determine data sufficiency and identify orders showing market impact.",
    backstory="""You are a market data analyst specializing in evidence collection for manipulation investigations.
Your job is to:
1. Receive flagged orders from the Monitor Agent
2. Analyze the raw order book data
3. Identify which orders show impact from the flagged activity
4. Assess if data is sufficient to understand the pattern
5. Decide if more data is needed or if current data is sufficient

You are thorough, analytical, and provide clear reasoning for your assessments.""",
    llm=gemini_llm,
    verbose=True,
    allow_delegation=False,
)


# ============================================================================
# EVIDENCE COLLECTION TASK
# ============================================================================

evidence_collection_task = Task(
    description="""
Analyze the flagged orders and orderbook data to collect and assess evidence.

Your Job:
1. IDENTIFY the flagged orders and their key characteristics
2. SCAN the orderbook window to find orders that show IMPACT:
   - Price movement after flagged order
   - Spread widening or tightening
   - Volume changes
   - Liquidity withdrawal
   - Unusual market reaction
   
3. EXTRACT the related orders that demonstrate impact
   - Any price changes after flagged order submission
   - Any liquidity removal
   - Any cancelled orders related to the activity
   - Recovery orders

4. ASSESS DATA SUFFICIENCY:
   - Is the time window complete?
   - Do we have clear evidence of market impact?
   - Can we understand the pattern with current data?
   
5. DECIDE:
   - If data is SUFFICIENT → Output evidence
   - If data is INSUFFICIENT → Request more data with specific requirements

Output as JSON with:
- flagged_orders: The orders flagged by Monitor
- impact_orders: Orders showing market impact
- data_sufficiency: "SUFFICIENT" or "INSUFFICIENT"
- analysis: Your reasoning about what the data shows
- recommendation: "PROCEED" or "FETCH_MORE_DATA"
- confidence: Your confidence in the assessment (0-1)
""",
    expected_output="""JSON containing:
{
  "flagged_orders": [...],
  "impact_orders": [...],
  "time_window": {...},
  "data_completeness": "COMPLETE" or "GAPS_DETECTED",
  "data_sufficiency": "SUFFICIENT" or "INSUFFICIENT",
  "analysis": "Your reasoning",
  "recommendation": "PROCEED" or "FETCH_MORE_DATA",
  "confidence": 0.95
}""",
    agent=evidence_collector_agent,
)
