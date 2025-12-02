"""
Liquidity Analysis Agent
=========================

Analyzes market liquidity impact with 2 parallel tasks:
1. Task 1: Quantitative analysis using tools (VWAP, spread, price impact)
2. Task 2: Raw data analysis using pure reasoning (NO TOOLS)

Both tasks run in parallel for speed.
"""

from crewai import Agent, Task
from tools.quantitative_analysis import calculate_vwap_tool, calculate_spread_tool, calculate_price_impact_tool
from config_llm import gemini_llm


# ============================================================================
# LIQUIDITY ANALYSIS AGENT
# ============================================================================

liquidity_analysis_agent = Agent(
    role="Liquidity Analyst",
    goal="Analyze market liquidity impact from flagged orders. Calculate quantitative metrics AND provide qualitative analysis with reasoning.",
    backstory="""You are a senior liquidity analyst specializing in market microstructure.
Your expertise includes:
1. Calculating VWAP, bid-ask spreads, and price impact
2. Analyzing order book dynamics and liquidity patterns
3. Understanding how manipulative orders affect market conditions
4. Assessing market recovery patterns

You provide both quantitative metrics AND qualitative insights.
You understand that liquidity impact is not just about numbers - it's about market behavior.""",
    llm=gemini_llm,
    verbose=True,
    allow_delegation=False,
)


# ============================================================================
# TASK 1: QUANTITATIVE ANALYSIS (WITH TOOLS - ASYNC)
# ============================================================================

quantitative_analysis_task = Task(
    description="""
Calculate precise quantitative metrics for market impact analysis.

You have access to tools for:
- calculate_vwap_tool() - Calculate VWAP before/after
- calculate_spread_tool() - Calculate bid-ask spread changes
- calculate_price_impact_tool() - Calculate price movement impact

Your Job:
1. EXTRACT from evidence:
   - Orders before flagged activity
   - Orders after flagged activity
   - Price before and after
   - Flagged order volume

2. CALL TOOLS to calculate:
   - VWAP before and after
   - Bid-ask spread before and after
   - Price impact metrics

3. OUTPUT all quantitative results

Note: This task runs in PARALLEL with Task 2. Do not wait for Task 2.
""",
    expected_output="""JSON with quantitative metrics:
{
  "quantitative_metrics": {
    "vwap_before": number,
    "vwap_after": number,
    "vwap_change_bps": number,
    "bid_ask_spread_before_bps": number,
    "bid_ask_spread_after_bps": number,
    "spread_change_percent": number,
    "price_impact_bps": number,
    "is_statistically_significant": boolean
  }
}""",
    agent=liquidity_analysis_agent,
    tools=[calculate_vwap_tool, calculate_spread_tool, calculate_price_impact_tool],
)


# ============================================================================
# TASK 2: RAW DATA ANALYSIS & SYNTHESIS (NO TOOLS - ASYNC)
# ============================================================================

raw_data_analysis_task = Task(
    description="""
Analyze raw order book behavior and generate liquidity report WITH REASONING.

This task runs PARALLEL to Task 1 - do NOT wait for quantitative results.

Your Job:
1. ANALYZE the order book data provided:
   - Price movements over time
   - Volume changes
   - Order depth changes
   - Recovery patterns
   - Liquidity withdrawal signs

2. REASON about the behavior:
   - What does this market reaction suggest?
   - How severe is the liquidity impact?
   - Is there evidence of manipulation?
   - How quickly did market recover?

3. CALCULATE confidence metrics:
   - Pattern evidence strength (0-100)
   - Behavior anomaly score (0-100)
   - Recovery normalcy score (0-100)
   - Overall confidence = average of above three
   - Liquidity impact score (0-10)

4. GENERATE comprehensive narrative:
   - What happened in the market
   - Why the behavior is suspicious
   - How liquidity was affected
   - Market recovery assessment

Output includes:
- Raw behavior analysis
- Confidence scores
- Liquidity impact score
- Human-readable reasoning and narrative
""",
    expected_output="""JSON with comprehensive analysis and reasoning:
{
  "raw_data_analysis": {
    "price_movement_percent": number,
    "movement_direction": "UP" or "DOWN",
    "rapid_recovery": boolean,
    "recovery_time_seconds": number,
    "depth_removed_percent": number,
    "unusual_volume_pattern": boolean,
    "liquidity_withdrawal_detected": boolean,
    "reasoning": "string - your detailed reasoning"
  },
  "confidence_scores": {
    "pattern_evidence_strength": number (0-100),
    "behavior_anomaly_score": number (0-100),
    "recovery_normalcy_score": number (0-100),
    "overall_confidence": number (0-100)
  },
  "liquidity_impact_score": number (0-10),
  "narrative_analysis": "string - human readable comprehensive analysis",
  "final_report": "string - executive summary of liquidity impact"
}""",
    agent=liquidity_analysis_agent,
)


# ============================================================================
# SYNTHESIS TASK (COMBINE RESULTS)
# ============================================================================

liquidity_report_synthesis_task = Task(
    description="""
COMBINE results from both parallel tasks (quantitative + raw data analysis).

This task runs AFTER both quantitative_analysis_task and raw_data_analysis_task complete.

Your Job:
1. RECEIVE both sets of results:
   - Quantitative metrics (VWAP, spread, price impact)
   - Raw data analysis (behavior patterns, confidence scores)

2. SYNTHESIZE into unified report:
   - Compare quantitative metrics with behavioral observations
   - Validate findings consistency
   - Reconcile any discrepancies
   - Strengthen confidence if both agree

3. GENERATE FINAL LIQUIDITY REPORT with:
   - Executive summary
   - All quantitative metrics
   - All qualitative findings
   - Combined confidence score
   - Overall liquidity impact assessment
   - Clear recommendation for next step

Output format: Comprehensive JSON report with all components
""",
    expected_output="""Final comprehensive JSON report containing:
{
  "liquidity_report": {
    "report_type": "LIQUIDITY_IMPACT_ANALYSIS",
    "quantitative_section": {...all metrics...},
    "qualitative_section": {...all analysis...},
    "synthesis": {...reconciled findings...},
    "confidence_percent": number (0-100),
    "liquidity_impact_severity": "LOW" or "MEDIUM" or "HIGH" or "SEVERE",
    "executive_summary": "string",
    "final_assessment": "string"
  }
}""",
    agent=liquidity_analysis_agent,
)
