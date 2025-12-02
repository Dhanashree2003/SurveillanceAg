# 🎯 SIMPLIFIED ARCHITECTURE - Prompt-Based Agents (NO TOOLS)

## Key Principle: Pure Agent Reasoning
✅ Agents receive data in prompts
✅ Agents THINK and ANALYZE
✅ Agents GENERATE reports
❌ NO function/method calls
❌ NO external tools (optional tool use only)

---

## 1️⃣ Evidence Collector Agent (SIMPLIFIED)

### Goal
Collect and analyze raw order data for flagged pattern, determine sufficiency, decide if more data needed.

### Single Task: `evidence_collection_and_analysis_task`

**Input to Agent:**
```
Agent RECEIVES as input (not in prompt):
- Flagged orders data (from Monitor Agent)
- Orderbook window data (from database)

Agent does NOT need prompts with pre-loaded data.
Data is passed as task context/input.

Your Job:
1. ANALYZE: The flagged orders and surrounding data
2. IDENTIFY: Which other rows show IMPACT (price movement, liquidity removal, etc)
3. ASSESS: Is data sufficient to understand the pattern?
4. DECIDE: 
   - If sufficient → Output collected evidence
   - If insufficient → Request more data with specific requirements

Output JSON:
{
  "flagged_orders": [...],
  "impact_orders": [...],
  "data_sufficiency": "SUFFICIENT" or "INSUFFICIENT",
  "analysis": "Your reasoning about significance",
  "recommendation": "PROCEED or FETCH_MORE_DATA"
}
```

**What Agent Does (NO TOOLS):**
- Reads the flagged orders from prompt
- Analyzes orderbook data provided in prompt
- Identifies impact rows by reasoning
- Decides sufficiency by assessment
- Generates evidence output
- No database calls, no tool invocations

**Example Agent Thinking:**
```
I see order 2001 (500 units) submitted at 224.00 at 09:30:00.001
Looking at subsequent rows:
- Row 3: Price moved to 223.98 (price impact detected)
- Row 5: Bid-ask spread widened (liquidity impact)
- Row 8: Order 2001 DELETED without execution (confirms spoofing)

This is sufficient data to show pattern.
I have flagged order + impact orders + timeline.
```

**Output Example:**
```json
{
  "flagged_orders": [
    {
      "order_id": 2001,
      "timestamp": "09:30:00.001",
      "type": "Submission",
      "size": 500,
      "price": 224.00
    }
  ],
  "impact_orders": [
    {
      "order_id": null,
      "timestamp": "09:30:00.003",
      "event": "Price moved to 223.98",
      "impact_type": "price_movement"
    },
    {
      "order_id": 2001,
      "timestamp": "09:30:00.008",
      "type": "Delete",
      "event": "Order cancelled without execution"
    }
  ],
  "data_sufficiency": "SUFFICIENT",
  "analysis": "Flagged order (2001) shows classic spoofing: large submission at 224.00, caused immediate price movement to 223.98, then cancelled before execution. Timeline shows 7ms from submission to cancellation. Surrounding orders show market impact.",
  "recommendation": "PROCEED",
  "confidence": 0.95
}
```

---

## 2️⃣ Liquidity Analysis Agent (SIMPLIFIED)

### Goal
Calculate liquidity metrics AND analyze price movements to generate comprehensive report.

### Two Tasks (Sequential):

#### Task 1: `quantitative_analysis_task` (WITH TOOL - ASYNC)

**Tools Available:**
- `calculate_vwap_tool()` - Calculate Volume-Weighted Average Price
- `calculate_spread_tool()` - Calculate bid-ask spread changes
- `calculate_price_impact_tool()` - Calculate price movement impact

**Input to Agent:**
```
Evidence data from Evidence Collector:
- Flagged orders
- Impact orders  
- Timeline with all order book snapshots

Your Job (USE TOOLS):
1. CALL calculate_vwap_tool() to compute:
   - VWAP before flagged order
   - VWAP after flagged order
   - VWAP change in basis points

2. CALL calculate_spread_tool() to compute:
   - Bid-Ask spread before
   - Bid-Ask spread after
   - Spread widening percentage

3. CALL calculate_price_impact_tool() to compute:
   - Price movement percentage
   - Slippage amount
   - Statistical significance

Output JSON:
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
}
```

**Agent Action:**
- Receives evidence data
- **USES TOOLS** to calculate precise metrics
- Tools handle all mathematical calculations
- Agent orchestrates tool calls
- Returns numeric results

**Example Agent Calculation:**
```
Orders before flag:
- Buy: 100 units @ 223.95
- Sell: 150 units @ 224.05
Total volume: 250 units

VWAP_before = (223.95*100 + 224.05*150) / 250 = 224.015

Orders after flag:
- Buy: 50 units @ 223.90
- Sell: 50 units @ 224.10
Total volume: 100 units

VWAP_after = (223.90*50 + 224.10*50) / 100 = 224.00

VWAP Change = (224.00 - 224.015) / 224.015 * 10000 = -1.5 bps
```

---

#### Task 2: `raw_data_analysis_and_synthesis_task` (NO TOOLS - ASYNC/PARALLEL)

**Input to Agent:**
```
1. Evidence data (from Evidence Collector)
2. Orderbook window data

Agent DOES NOT wait for Task 1 - runs in PARALLEL

Your Job (NO TOOLS):
ANALYZE raw data for:
- Price movement patterns
- Price impact
- Fluctuations
- Liquidity behavior
- Volume patterns
- Recovery behavior

REASON through:
- What does this market behavior indicate?
- How severe is the liquidity impact?
- What confidence can we assign?
- Generate comprehensive narrative report

Output JSON:
{
  "raw_data_analysis": {
    "price_movement_percent": number,
    "movement_direction": "UP" or "DOWN",
    "rapid_recovery": boolean,
    "recovery_time_seconds": number,
    "depth_removed_percent": number,
    "unusual_volume_pattern": boolean,
    "liquidity_withdrawal_detected": boolean,
    "reasoning": "string - your analysis of why these patterns matter"
  },
  "liquidity_impact_score": number (0-10),
  "confidence_in_manipulation": number (0-100),
  "final_report": "string with comprehensive analysis and reasoning"
}
```

**Agent Action:**
- Receives evidence data (DOES NOT wait for Task 1)
- THINKS about order book behavior
- ANALYZES raw patterns
- REASONS through significance
- GENERATES narrative report
- All reasoning-based, NO TOOLS
- RUNS PARALLEL with Task 1

**How Confidence is Calculated:**
```
confidence = (
  pattern_match_strength (0-100) * 0.3 +
  quantitative_significance (0-100) * 0.3 +
  raw_data_evidence_strength (0-100) * 0.2 +
  statistical_significance (0-100) * 0.2
)

Pattern Match: How well does it match known spoofing pattern?
Quantitative: Are metrics statistically significant?
Raw Data: Does actual behavior match spoofing behavior?
Statistical: Is price impact beyond normal noise?

Example:
- Pattern Match: 95 (perfect spoofing signature)
- Quantitative: 85 (7 bps impact is significant)
- Raw Data: 90 (classic behavior)
- Statistical: 80 (within 2 std dev)

Confidence = 95*0.3 + 85*0.3 + 90*0.2 + 80*0.2 = 89%
```

**Liquidity Impact Score Calculation:**
```
impact_score = (
  vwap_change_severity (0-10) * 0.25 +
  spread_widening_severity (0-10) * 0.25 +
  recovery_speed_severity (0-10) * 0.25 +
  depth_removal_severity (0-10) * 0.25
)

Severity scales (example):
- 0-2: Minimal impact
- 3-4: Minor impact
- 5-6: Moderate impact
- 7-8: Significant impact
- 9-10: Severe impact
```

**Example Task 2 Output:**
```json
{
  "raw_data_analysis": {
    "price_movement_percent": -0.089,
    "movement_direction": "DOWN",
    "rapid_recovery": true,
    "recovery_time_seconds": 3,
    "depth_removed_percent": 45,
    "unusual_volume_pattern": true,
    "liquidity_withdrawal_detected": true
  },
  "liquidity_impact_score": 8.2,
  "confidence_in_manipulation": 89,
  "final_report": "Analysis shows strong evidence of spoofing. Order 2001 (500 units) created artificial demand at 224.00, moved price down 0.89 basis points, widened spreads by 86.7%, removed 45% of market depth, then was cancelled. Market recovered in 3 seconds. VWAP impact: -1.5 bps. This is statistically significant market manipulation with 89% confidence."
}
```

---

## 3️⃣ Orchestrator Agent (SIMPLIFIED & ENHANCED)

### Goal
Validate evidence, compare against rulebook, generate alert, provide feedback.

### Combined Tasks (3 instead of 4):

#### Task 1: `evidence_validation_and_pattern_matching_task`

**Input to Agent:**
```
1. Monitor Agent findings:
   - Pattern: SPOOFING
   - Confidence: 95%

2. Evidence Collector output:
   - Flagged orders
   - Impact orders
   - Timeline

3. Liquidity Agent output:
   - Quantitative metrics
   - Liquidity impact score
   - Confidence

4. RULEBOOK (in agent's system prompt):

RULEBOOK - SPOOFING PATTERN:
- Large order submission (>= 350 units)
- Near best price (<= $0.05 from best)
- Quick cancellation (<= 10ms)
- Price movement detected (>= $0.01)
- No execution recorded
- Confidence threshold: >= 70%

RULEBOOK - LAYERING PATTERN:
[similar structure]

PAST EXPERIENCES:
- Alert 001: TRUE POSITIVE - Order 5001 showed all spoofing markers, validated by compliance
- Alert 002: FALSE POSITIVE - Order 5002 looked like spoofing but was legitimate hedge
- Alert 003: TRUE POSITIVE - Order 5003 classic layering with coordinated cancel

Your Job:
1. CHECK: Does evidence match SPOOFING rules? ✅
2. ASSESS: How many rules matched? 
3. CROSS-CHECK: Similar past experiences?
4. OUTPUT: Validation result + Risk score

Output JSON:
{
  "pattern_type": "SPOOFING",
  "rules_matched": [
    {"rule": "large_order", "matched": true, "value": "500 >= 350"},
    {"rule": "near_best_price", "matched": true, "value": "$0.02 <= $0.05"},
    {"rule": "quick_cancel", "matched": true, "value": "5ms <= 10ms"},
    {"rule": "price_movement", "matched": true, "value": "$0.02 >= $0.01"}
  ],
  "rules_matched_percent": 100,
  "similar_past_alerts": ["ALERT_001"],
  "validation_result": "TRUE_POSITIVE",
  "risk_score": 9.2
}
```

**Agent Action:**
- Reads all inputs
- THINKS about each rule
- Checks evidence against rulebook
- Compares with past experiences stored in system prompt
- Validates pattern match
- Outputs structured validation

---

#### Task 2: `alert_report_generation_task`

**Input to Agent:**
```
All previous outputs combined:
- Monitor findings
- Evidence
- Liquidity analysis
- Pattern validation

Your Job:
GENERATE comprehensive, human-readable alert report with:
1. Executive Summary
2. What happened (timeline)
3. Why it's suspicious (reasoning)
4. Market impact (numbers + interpretation)
5. Manipulation evidence (rule matches)
6. Final conclusion
7. Recommended action

Output JSON:
{
  "alert_id": "ALERT_20251201_001",
  "timestamp": "2025-12-01 09:30:00",
  "status": "VALIDATED_TRUE_POSITIVE",
  
  "executive_summary": {
    "manipulation_type": "SPOOFING",
    "confidence_percent": 89,
    "risk_score": 9.2,
    "action": "INVESTIGATE"
  },
  
  "timeline": [
    {"time": "09:30:00.001", "event": "Order 2001 submitted", "size": 500, "price": 224.00},
    {"time": "09:30:00.003", "event": "Price moved to 223.98"},
    {"time": "09:30:00.008", "event": "Order 2001 deleted"}
  ],
  
  "narrative": "string - full human readable story",
  
  "evidence_strength": "STRONG",
  "market_impact": {
    "vwap_impact_bps": 7,
    "spread_widening": "86.7%",
    "statistically_significant": true
  },
  
  "rule_matches": "all 4 spoofing rules matched",
  "similar_cases": "matches historical alert 001",
  
  "conclusion": "This is confirmed spoofing. Order created artificial demand, manipulated price, then cancelled. High confidence.",
  "recommended_action": "ESCALATE_TO_COMPLIANCE"
}
```

---

#### Task 3: `feedback_generation_task`

**Input to Agent:**
```
Validation results from Task 1 & 2

Your Job:
ASSESS Monitor Agent's performance:
1. Was detection ACCURATE? TRUE_POSITIVE confirmed
2. Monitor confidence (95%) vs Actual confidence (89%) → Close match
3. Should Monitor adjust thresholds? NO - detection was excellent
4. What feedback to send?

Output JSON:
{
  "monitor_performance": "EXCELLENT",
  "detection_accuracy": 0.95,
  "confidence_match": "95% vs 89% - Very close",
  "threshold_adjustment_needed": false,
  "kb_adjustment": null,
  "feedback": "Your SPOOFING detection was accurate. All 4 rules matched. Confidence estimate (95%) was very close to actual (89%). Keep current thresholds. Consider increasing confidence slightly on large orders (>400 units) with price movement.",
  "learning": "This is a validated TRUE POSITIVE. Monitor agent's pattern recognition is working well."
}
```

**Agent Action:**
- Analyzes Monitor's detection accuracy
- Compares predicted confidence with actual
- Determines if KB adjustment needed
- Provides constructive feedback
- Suggests improvements

---

## 📊 Data Flow (Simplified)

```
Monitor Agent (Existing)
    ↓ Flags: SPOOFING, Confidence 95%
    
    ├─→ Evidence Collector Agent (1 Task)
    │   Input: Flagged orders + Window data
    │   Process: ANALYZE → Collect relevant data → Assess sufficiency
    │   Output: Evidence JSON (flagged + impact orders)
    │
    └─→ Liquidity Analysis Agent (2 Tasks - Sequential)
        ├─ Task 1: Calculate VWAP, spread, impact
        │ Input: Evidence data
        │ Process: CALCULATE metrics
        │ Output: Quantitative results
        │
        └─ Task 2: Analyze raw data + Synthesis
          Input: Evidence + Quantitative results
          Process: ANALYZE behavior + CALCULATE confidence + GENERATE report
          Output: Liquidity report with confidence
          
          ↓
          
Orchestrator Agent (3 Tasks - Sequential)
    ├─ Task 1: Validate against rulebook + Pattern matching
    │ Input: All above outputs + Rulebook in prompt
    │ Process: CHECK rules + COMPARE with past + VALIDATE
    │ Output: Validation + Risk score
    │
    ├─ Task 2: Generate alert report
    │ Input: Validation + All previous outputs
    │ Process: SYNTHESIZE → FORMAT → GENERATE narrative
    │ Output: Human-readable alert report
    │
    └─ Task 3: Generate feedback
      Input: Validation results
      Process: ASSESS accuracy + COMPARE confidence + DETERMINE feedback
      Output: Feedback to Monitor Agent
      
      ↓
      
Monitor Agent Receives Feedback
    └─→ Updates Knowledge Base (Learning Task)
```

---

## 🎯 Key Implementation Guidelines

### NO Tools Principle
- ✅ Agent receives ALL data in prompt
- ✅ Agent REASONS through analysis
- ✅ Agent CALCULATES using formulas in prompt
- ✅ Agent GENERATES outputs
- ❌ NO database calls
- ❌ NO function invocations
- ❌ NO external tool reliance

### Prompt-Based Design
Each agent's task prompt includes:
1. **Input Data** - Everything agent needs
2. **Analysis Instructions** - What to think about
3. **Output Format** - Expected JSON structure
4. **Context** - Rulebook, past experiences (stored in system prompt)

### Confidence Calculation
Formula integrated INTO agent reasoning:
```
Agent reads: Pattern match (95), Quantitative sig (85), Raw data (90), Statistical (80)
Agent calculates: 95*0.3 + 85*0.3 + 90*0.2 + 80*0.2 = 89%
Agent outputs: Confidence: 89%
```

### Memory & Rulebook
- Stored in AGENT'S SYSTEM PROMPT (not separate file)
- Agent has context of all patterns and past experiences
- Agent REASONS about pattern matches

---

## 📁 Simplified File Structure

```
backend/
├── agents/
│   ├── monitor_agent2.py          ✅ EXISTING
│   ├── evidence_collector_agent.py ❌ NEW (1 task)
│   ├── liquidity_analysis_agent.py ❌ NEW (2 tasks)
│   └── orchestrator_agent2.py     ✅ EXISTING (update to 3 tasks)
│
├── db_config.py                   ✅ EXISTING
├── main_full_system.py            ❌ NEW (orchestrate all agents)
│
└── No separate tools/ or data/ folders needed
```

---

## ✅ Summary - Pure Prompt-Based Approach

**Evidence Collector:**
- ✅ 1 task (not 3)
- ✅ Analyzes data + decides sufficiency
- ✅ NO tools needed
- ✅ Prompt-based reasoning

**Liquidity Agent:**
- ✅ 2 tasks sequential
- ✅ Task 1: Calculate metrics (agent does math)
- ✅ Task 2: Analyze + Synthesize + Generate report
- ✅ Confidence calculated in agent reasoning
- ✅ NO tools (all in prompts)

**Orchestrator:**
- ✅ 3 tasks (combined validation+report)
- ✅ Rulebook in system prompt
- ✅ Past experiences in system prompt
- ✅ Agent compares evidence against rulebook
- ✅ Agent generates human-readable report
- ✅ Agent provides feedback
- ✅ NO tools needed

**Philosophy:**
- Pure agent reasoning
- Prompts contain all context
- Agents THINK not EXECUTE
- Focus on LLM capabilities not code functions

---

## Ready to Build?

This simplified, prompt-based architecture is:
✅ Cleaner than original plan
✅ Fewer tasks
✅ No tool dependency
✅ All reasoning-based
✅ Confidence calculation integrated
✅ Human-readable outputs

**Shall I start implementing these 3 agents following this plan?**
