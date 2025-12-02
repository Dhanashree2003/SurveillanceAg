"""
Enhanced Orchestrator Agent
============================

Validates evidence, generates alert reports, and provides feedback.
3 tasks:
1. Evidence Validation + Pattern Matching (against rulebook)
2. Alert Report Generation (human-readable)
3. Feedback Generation (for Monitor Agent improvement)

Uses rulebook and past experiences in system prompt memory.
"""

from crewai import Agent, Task
import json
from config_llm import gemini_llm

# ============================================================================
# RULEBOOK - KNOWN MANIPULATION PATTERNS
# ============================================================================

RULEBOOK = {
    "SPOOFING": {
        "description": "Large order submission near best price, quickly cancelled, causes price movement",
        "rules": [
            {
                "name": "large_order",
                "condition": "Order size >= 350 units",
                "weight": 0.30
            },
            {
                "name": "near_best_price",
                "condition": "Order price within $0.05 of best bid/ask",
                "weight": 0.25
            },
            {
                "name": "quick_cancellation",
                "condition": "Cancelled within 10 milliseconds of submission",
                "weight": 0.25
            },
            {
                "name": "price_movement",
                "condition": "Market price moves >= $0.01 after order",
                "weight": 0.20
            }
        ],
        "confidence_threshold": 0.70,
        "min_rules_matched": 3
    },
    "LAYERING": {
        "description": "Multiple coordinated orders at different price levels, cancelled together before execution",
        "rules": [
            {
                "name": "multiple_orders",
                "condition": "3+ orders from same actor within 100ms",
                "weight": 0.35
            },
            {
                "name": "different_prices",
                "condition": "Orders at different price levels (spread >= $0.02)",
                "weight": 0.25
            },
            {
                "name": "large_aggregate_size",
                "condition": "Total aggregate size >= 400 units",
                "weight": 0.20
            },
            {
                "name": "coordinated_cancel",
                "condition": "2+ orders cancelled together within 50ms",
                "weight": 0.20
            }
        ],
        "confidence_threshold": 0.65,
        "min_rules_matched": 3
    },
    "WASH_TRADING": {
        "description": "Matching buy/sell orders with no price impact, artificial volume creation",
        "rules": [
            {
                "name": "rapid_buy_sell",
                "condition": "Buy and sell from same actor within 10ms",
                "weight": 0.35
            },
            {
                "name": "matching_sizes",
                "condition": "Buy/sell sizes match within 5%",
                "weight": 0.30
            },
            {
                "name": "no_price_impact",
                "condition": "Market price unchanged after transaction",
                "weight": 0.35
            }
        ],
        "confidence_threshold": 0.60,
        "min_rules_matched": 2
    },
    "ORDER_BOOK_MANIPULATION": {
        "description": "Hidden orders that create false depth, then cancelled before execution",
        "rules": [
            {
                "name": "hidden_orders",
                "condition": "Orders far from best price (spread >= $0.10)",
                "weight": 0.30
            },
            {
                "name": "cancel_before_trade",
                "condition": "Orders cancelled before execution (no trade matched)",
                "weight": 0.35
            },
            {
                "name": "sudden_depth_removal",
                "condition": "Depth removal >= 50% when orders cancelled",
                "weight": 0.35
            }
        ],
        "confidence_threshold": 0.65,
        "min_rules_matched": 2
    }
}

# ============================================================================
# PAST EXPERIENCES - EXAMPLE ALERTS
# ============================================================================

PAST_EXPERIENCES = [
    {
        "alert_id": "ALERT_20251129_001",
        "pattern": "SPOOFING",
        "order_id": 5001,
        "result": "TRUE_POSITIVE",
        "details": "Order 5001 (500 units) submitted at $224.00, cancelled after 5ms. Price moved $0.02. All spoofing rules matched.",
        "confidence": 0.95
    },
    {
        "alert_id": "ALERT_20251128_002",
        "pattern": "SPOOFING",
        "order_id": 5002,
        "result": "FALSE_POSITIVE",
        "details": "Order 5002 (250 units) looked like spoofing but was legitimate hedge by institution. Size was just under threshold.",
        "confidence": 0.65
    },
    {
        "alert_id": "ALERT_20251127_003",
        "pattern": "LAYERING",
        "order_id": 5003,
        "result": "TRUE_POSITIVE",
        "details": "3 orders (100 each) at $223.95, $224.00, $224.05 submitted within 50ms. All cancelled together. Classic layering.",
        "confidence": 0.92
    }
]

# ============================================================================
# ORCHESTRATOR AGENT
# ============================================================================

orchestrator_agent = Agent(
    role="Market Surveillance Orchestrator",
    goal="Validate flagged market manipulation patterns, generate comprehensive alert reports, and provide feedback for continuous improvement.",
    backstory=f"""You are a senior market surveillance investigator with deep knowledge of market manipulation patterns.

You have access to a comprehensive RULEBOOK of known manipulation patterns:
{json.dumps(RULEBOOK, indent=2)}

You have analyzed hundreds of cases. Here are key learnings from PAST EXPERIENCES:
{json.dumps(PAST_EXPERIENCES, indent=2)}

Your expertise includes:
1. Validating patterns against established rulebook
2. Cross-referencing with past experiences for pattern matching
3. Generating clear, actionable alert reports for compliance teams
4. Providing constructive feedback to help detection systems improve
5. Calculating risk scores based on evidence strength
6. Writing human-readable narratives for non-technical stakeholders

You are thorough, accurate, and always provide clear reasoning for your conclusions.""",
    llm=gemini_llm,
    verbose=True,
    allow_delegation=False,
)

# ============================================================================
# TASK 1: EVIDENCE VALIDATION + PATTERN MATCHING
# ============================================================================

evidence_validation_task = Task(
    description=f"""
Validate the flagged pattern against the established RULEBOOK.

You have received:
1. Monitor Agent findings (pattern type + confidence)
2. Evidence Collector output (raw data + impact orders)
3. Liquidity Analysis output (quantitative metrics + analysis)

Your Job:
1. IDENTIFY the pattern type (SPOOFING, LAYERING, WASH_TRADING, ORDER_BOOK_MANIPULATION)

2. CHECK against RULEBOOK:
   For each rule in the pattern:
   - Does the evidence match this rule?
   - How strong is the match? (0-100%)
   - Calculate: (Sum of matched rule weights) / (Sum of all rule weights)
   
3. COMPARE with PAST EXPERIENCES:
   - Are there similar past alerts?
   - Were they TRUE_POSITIVE or FALSE_POSITIVE?
   - What was the outcome?
   
4. VALIDATE:
   - Do quantitative metrics support the pattern?
   - Does liquidity analysis confirm market impact?
   - Is confidence >= pattern threshold?
   
5. DECIDE:
   - Is this TRUE_POSITIVE (confirmed manipulation)?
   - Is this FALSE_POSITIVE (false alarm)?
   - What is the risk score (0-10)?

OUTPUT comprehensive validation with:
- Pattern match analysis
- Rules matched and their strength
- Comparison with past experiences
- Final validation decision
- Risk score
""",
    expected_output="""JSON with validation results:
{
  "pattern_type": "SPOOFING" or other,
  "rules_matched": [
    {
      "rule_name": "string",
      "matched": boolean,
      "strength": number (0-100),
      "evidence": "string"
    }
  ],
  "total_rules_matched": number,
  "pattern_match_strength": number (0-100),
  "similar_past_alerts": [alert summaries],
  "past_alert_results": ["TRUE_POSITIVE", "FALSE_POSITIVE"],
  "validation_result": "TRUE_POSITIVE" or "FALSE_POSITIVE",
  "risk_score": number (0-10),
  "reasoning": "string - detailed reasoning"
}""",
    agent=orchestrator_agent,
)

# ============================================================================
# TASK 2: ALERT REPORT GENERATION
# ============================================================================

alert_report_generation_task = Task(
    description="""
Generate a comprehensive, human-readable alert report for compliance teams.

Input: Results from Task 1 (validation) + all previous agent outputs

Your Job:
1. CREATE EXECUTIVE SUMMARY:
   - What manipulation pattern was detected?
   - Confidence level
   - Risk score
   - Recommended action

2. DESCRIBE WHAT HAPPENED:
   - Timeline of events
   - Detailed order information
   - Market conditions before/after

3. EXPLAIN WHY IT'S SUSPICIOUS:
   - Which rules were violated
   - How does this match known manipulation patterns
   - What evidence supports this conclusion

4. QUANTIFY MARKET IMPACT:
   - VWAP impact
   - Spread widening
   - Liquidity removal
   - Price movement
   - All in plain language

5. STATE FINAL CONCLUSION:
   - Is this confirmed market manipulation?
   - Which specific pattern was detected?
   - Severity level (LOW/MEDIUM/HIGH/SEVERE)
   - Recommended next steps

OUTPUT: Comprehensive alert report suitable for compliance review
""",
    expected_output="""JSON with complete alert report:
{
  "alert_id": "ALERT_20251201_XXX",
  "timestamp": "ISO timestamp",
  "status": "VALIDATED_TRUE_POSITIVE" or "REJECTED_FALSE_POSITIVE",
  
  "executive_summary": {
    "pattern_detected": "SPOOFING",
    "confidence_percent": number,
    "risk_score": number (0-10),
    "severity": "LOW/MEDIUM/HIGH/SEVERE",
    "action_recommended": "INVESTIGATE/ESCALATE/CLOSE"
  },
  
  "timeline": [
    {
      "timestamp": "ISO",
      "event": "string",
      "order_id": "string",
      "details": "string"
    }
  ],
  
  "pattern_analysis": {
    "pattern_type": "string",
    "rules_matched": number,
    "rules_description": "string"
  },
  
  "market_impact": {
    "vwap_impact_bps": number,
    "spread_change_percent": number,
    "liquidity_removed": "string",
    "price_movement": "string",
    "recovery_time": "string",
    "impact_narrative": "string - plain language explanation"
  },
  
  "evidence_summary": {
    "flagged_orders": [...],
    "impact_observed": "string",
    "confidence": number
  },
  
  "conclusion": "string - executive narrative",
  "recommendation": "string - next steps"
}""",
    agent=orchestrator_agent,
)

# ============================================================================
# TASK 3: FEEDBACK GENERATION
# ============================================================================

feedback_generation_task = Task(
    description="""
Provide constructive feedback to Monitor Agent for continuous improvement.

Input: Validation results from Task 1

Your Job:
1. ASSESS Monitor Agent's performance:
   - Detection accuracy (was it correct?)
   - Confidence estimation (was estimate close to actual?)
   - Pattern recognition quality

2. COMPARE:
   - Monitor confidence vs Orchestrator confidence
   - Monitor pattern classification vs actual pattern
   - Time to detection

3. PROVIDE FEEDBACK:
   - Was detection ACCURATE? TRUE_POSITIVE or FALSE_POSITIVE?
   - How close was Monitor's confidence estimate?
   - Should Monitor adjust its thresholds?
   - Which rules performed well?
   - Which rules need tuning?

4. SUGGEST IMPROVEMENTS:
   - If TRUE_POSITIVE: "Keep current thresholds, good detection"
   - If FALSE_POSITIVE: "Increase threshold for [rule], too sensitive"
   - Any pattern misclassification? Suggest correction
   - Any confidence estimation errors? Explain adjustment

OUTPUT: Specific, actionable feedback for Monitor Agent learning
""",
    expected_output="""JSON with feedback for Monitor Agent:
{
  "feedback_id": "FEEDBACK_20251201_XXX",
  "monitor_performance": "EXCELLENT" or "GOOD" or "NEEDS_IMPROVEMENT",
  
  "detection_accuracy": {
    "was_correct": boolean,
    "pattern_correctly_classified": boolean,
    "confidence_estimate_vs_actual": {
      "monitor_confidence": number,
      "orchestrator_confidence": number,
      "difference": number,
      "assessment": "string"
    }
  },
  
  "threshold_adjustments": {
    "needed": boolean,
    "recommendations": [
      {
        "rule": "string",
        "current_threshold": number,
        "suggested_threshold": number,
        "reason": "string"
      }
    ]
  },
  
  "learning_points": [
    "string - specific insight"
  ],
  
  "feedback_message": "string - constructive feedback for Monitor Agent",
  
  "kb_update_suggestions": {
    "increase_strictness": boolean,
    "decrease_strictness": boolean,
    "adjust_weights": boolean,
    "specific_changes": "string"
  }
}""",
    agent=orchestrator_agent,
)
