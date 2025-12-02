"""
Monitor Agent v2 - Pure Agentic Pattern Detection
==================================================

PURE AGENTIC APPROACH:
- Agent SEES order book rows directly
- Agent THINKS about each row  
- Agent DECIDES if it matches KB rules
- NO helper functions, NO calculations
- Agent created as CrewAI Agent instance
- Knowledge Base is rules that agent reads and applies
"""

import json
from crewai import Agent, Task
from config_llm import gemini_llm


# ============================================================================
# KNOWLEDGE BASE - Rules that Agent Reads and Applies
# ============================================================================

KNOWLEDGE_BASE = {
    "spoofing": {
        "description": "Large order placed near best price, quickly canceled to manipulate market",
        "rule_name": "Spoofing Attack Pattern",
        "conditions": [
            {
                "name": "large_order",
                "description": "Order size is significantly larger than typical orders in this window",
                "check": "Is order_qty >= 250 units?",
                "weight": 0.30
            },
            {
                "name": "near_best_price",
                "description": "Order placed at or very close to current best ask/bid",
                "check": "Is order_price within $0.05 of best_price?",
                "weight": 0.25
            },
            {
                "name": "quick_cancel",
                "description": "Order cancelled within a few events (not actual trade)",
                "check": "Is there a Delete event for this order_id within next 5 rows?",
                "weight": 0.25
            },
            {
                "name": "price_move_after_cancel",
                "description": "Price moves in expected direction after cancellation",
                "check": "Does price move >= $0.01 in direction of the spoof order?",
                "weight": 0.20
            }
        ],
        "decision_threshold": "Flag if 3+ conditions are TRUE or confidence > 70%",
        "confidence_threshold": 0.70,
        "active": True
    },
    
    "layering": {
        "description": "Multiple coordinated orders at different price levels to create false liquidity",
        "rule_name": "Layering Attack Pattern",
        "conditions": [
            {
                "name": "multiple_orders",
                "description": "Multiple orders submitted by same trader in quick succession",
                "check": "Are there 3+ orders with same direction within 10 consecutive rows?",
                "weight": 0.35
            },
            {
                "name": "different_price_levels",
                "description": "Orders placed at different price levels, not just one price",
                "check": "Do orders span price range >= $0.02?",
                "weight": 0.25
            },
            {
                "name": "large_aggregate_size",
                "description": "Combined size of stacked orders is much larger than typical",
                "check": "Is total_qty of stacked orders >= 400 units?",
                "weight": 0.20
            },
            {
                "name": "coordinated_cancel",
                "description": "All stacked orders cancelled within few events of each other",
                "check": "Are 2+ Delete events for these orders within 5 consecutive rows?",
                "weight": 0.20
            }
        ],
        "decision_threshold": "Flag if 3+ conditions are TRUE or confidence > 65%",
        "confidence_threshold": 0.65,
        "active": True
    },
    
    "wash_trading": {
        "description": "Artificial trades between related parties to create false volume",
        "rule_name": "Wash Trading Pattern",
        "conditions": [
            {
                "name": "rapid_buy_sell",
                "description": "Same order appears as both buy and sell in short time",
                "check": "Is there a Buy followed by Sell within 10 rows?",
                "weight": 0.35
            },
            {
                "name": "matching_size",
                "description": "Buy and sell orders have matching or near-matching sizes",
                "check": "Do matched buy/sell orders have size difference <= 5%?",
                "weight": 0.30
            },
            {
                "name": "no_price_impact",
                "description": "Despite large trades, bid-ask spread stays constant",
                "check": "Does bid-ask remain within 1% after wash trades?",
                "weight": 0.35
            }
        ],
        "decision_threshold": "Flag if 2+ conditions are TRUE or confidence > 60%",
        "confidence_threshold": 0.60,
        "active": True
    },
    
    "order_book_manipulation": {
        "description": "Fake depth added to order book at non-competitive prices",
        "rule_name": "Order Book Depth Manipulation Pattern",
        "conditions": [
            {
                "name": "hidden_orders",
                "description": "Large orders placed far from best price",
                "check": "Is order_price more than $0.10 away from best price with size >= 200?",
                "weight": 0.30
            },
            {
                "name": "cancel_before_trade",
                "description": "These orders cancelled before they could be executed",
                "check": "Is order cancelled within 10 rows without execution?",
                "weight": 0.35
            },
            {
                "name": "sudden_depth_removal",
                "description": "When orders cancelled, depth disappears from book",
                "check": "Does ask_size1 or bid_size1 decrease by 50%+ after cancel?",
                "weight": 0.35
            }
        ],
        "decision_threshold": "Flag if 2+ conditions are TRUE or confidence > 65%",
        "confidence_threshold": 0.65,
        "active": True
    }
}


# ============================================================================
# LEARNING HISTORY - Stored globally, updated by agents
# ============================================================================

LEARNING_HISTORY = {
    "feedback_received": [],
    "rule_adjustments": [],
    "true_positives": 0,
    "false_positives": 0,
}


# ============================================================================
# MONITOR AGENT v2 - PURE AGENTIC (CrewAI Agent Instance)
# ============================================================================

monitor_agent_v2 = Agent(
    role="Market Monitor Agent",
    goal="Carefully scan order book rows and identify suspicious market manipulation patterns using KB rules",
    backstory=(
        "You are an expert market surveillance analyst with deep knowledge of market manipulation tactics. "
        "You have been trained to recognize spoofing, layering, wash trading, and order book depth manipulation. "
        "When you see order book data, you carefully examine each row against your knowledge base of patterns. "
        "You think through each condition systematically, note when conditions are met, and calculate confidence. "
        "You flag suspicious activity ONLY when you are confident based on the pattern rules you know. "
        "You explain your reasoning clearly so the Evidence Collector can understand why you flagged something. "
        "NO HELPER FUNCTIONS. NO CALCULATIONS. JUST THINKING AND DECIDING."
    ),
    llm=gemini_llm,
    verbose=True,
)


# ============================================================================
# DETECTION TASK - Agent SEES data and THINKS about it
# ============================================================================

detection_task = Task(
    description=f"""
You are analyzing a window of order book rows. 

Here is your KNOWLEDGE BASE with pattern rules you must apply:
{json.dumps(KNOWLEDGE_BASE, indent=2)}

YOUR INSTRUCTIONS:
1. READ each row carefully from the window
2. LOOK FOR suspicious patterns matching the KB rules
3. For SPOOFING: Check if row shows:
   - A large order (>= 250 units)?
   - Near the best price (within $0.05)?
   - Quick cancellation within next 5 rows?
   - Price move after cancellation?
   If 3+ conditions TRUE → FLAG as SPOOFING with high confidence

4. For LAYERING: Check if rows show:
   - Multiple orders (3+) in same direction?
   - Different price levels (span >= $0.02)?
   - Large aggregate size (>= 400 units)?
   - Coordinated cancellation?
   If 3+ conditions TRUE → FLAG as LAYERING with high confidence

5. For WASH TRADING: Check if rows show:
   - Same order ID appears as both Buy and Sell?
   - Matching sizes (difference <= 5%)?
   - No bid-ask spread change?
   If 2+ conditions TRUE → FLAG as WASH_TRADING with high confidence

6. For ORDER BOOK MANIPULATION: Check if rows show:
   - Hidden orders (far from best price, size >= 200)?
   - Orders cancelled within 10 rows without trade?
   - Sudden depth removal after cancel?
   If 2+ conditions TRUE → FLAG as ORDER_BOOK_MANIPULATION

7. RETURN JSON with findings:
{{
  "window_summary": "Brief description of what you observed",
  "suspicious_rows": [
    {{
      "row_index": X,
      "timestamp": "HH:MM:SS.mmm",
      "order_id": "ID",
      "pattern_detected": "spoofing/layering/wash_trading/order_book_manipulation",
      "confidence": 0.XX,
      "reasoning": "Step-by-step explanation of why you flagged this",
      "conditions_met": ["condition1", "condition2", "condition3"]
    }}
  ]
}}

DO NOT use python code. DO NOT do calculations. JUST THINK and DECIDE.
When you see rows, ask yourself: "Does this match spoofing? Does this match layering?"
Explain your THINKING PROCESS clearly.
""",
    expected_output=(
        "JSON with suspicious_rows array containing: "
        "row_index, timestamp, order_id, pattern_detected, confidence, reasoning, conditions_met"
    ),
    agent=monitor_agent_v2,
)


# ============================================================================
# DATA LOADING TASK - Load window from MySQL database
# ============================================================================

from tools.load_data_from_db import load_orderbook_window, get_orderbook_stats

data_loading_task = Task(
    description="""
Load a 25-row window of orderbook data from the MySQL database using the tools provided.
Use load_orderbook_window() tool to get the data.
Return the window data as JSON that the Monitor Agent can analyze.
""",
    expected_output="JSON with orderbook window data (25 rows with all columns)",
    agent=monitor_agent_v2,
    tools=[load_orderbook_window, get_orderbook_stats],
)
