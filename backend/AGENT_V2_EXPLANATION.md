# Monitor Agent v1 vs v2 - Comparison

## Quick Summary

| Aspect | Monitor Agent v1 | Monitor Agent v2 |
|--------|-----------------|-----------------|
| **Knowledge** | External tools | Embedded knowledge base |
| **Detection Method** | Calls tool functions | Agent reasoning |
| **Learning** | None | Dynamic improvement |
| **Code Type** | Python functions | Agent decision-making |
| **Feedback Loop** | Not used | Orchestrator → Agent learning |

---

## Detailed Comparison

### Monitor Agent v1 (Original - Tool-Based)

```python
# v1: Agent CALLS tools
monitor_agent = Agent(
    tools=[load_csv_and_process_windows, detect_suspicious_patterns],  # External tools
)

monitor_task = Task(
    description="Call tools to detect patterns",
)

# When task runs:
# 1. Agent receives task
# 2. Agent calls tool: detect_suspicious_patterns()
# 3. Tool function executes detection logic
# 4. Tool returns results
# 5. Task completes
```

**Characteristics:**
- ❌ Not real agent reasoning
- ❌ Tools are just Python functions
- ❌ No knowledge in the agent
- ❌ No learning mechanism
- ❌ Detection logic is in functions, not agent

---

### Monitor Agent v2 (New - Knowledge-Based with Learning)

```python
# v2: Agent HAS embedded knowledge base
class AdvancedMonitorAgent:
    def __init__(self):
        self.knowledge_base = KnowledgeBase()  # EMBEDDED in agent
    
    def analyze_patterns(self, window_data):
        # Agent REASONS directly (no tools)
        spoofing = self.knowledge_base.detect_spoofing(window_data)
        layering = self.knowledge_base.detect_layering(window_data)
        return detections

# When analysis runs:
# 1. Agent has embedded knowledge base
# 2. Agent reasons: "Let me apply my pattern knowledge..."
# 3. Agent checks: "Is this large order? Quick cancellation? Price movement?"
# 4. Agent decides: "Confidence is 0.75, so this is spoofing"
# 5. Agent returns detection with reasoning
# 6. Later: Receives feedback from orchestrator
# 7. Agent learns: "Adjust my rules for next time"
```

**Characteristics:**
- ✅ True agent reasoning (not just function calls)
- ✅ Knowledge base is an AGENT FIELD
- ✅ Agent has memory of patterns
- ✅ Agent learns from feedback
- ✅ Decision logic is in agent, not external

---

## Code Structure Example

### v1: External Tool-Based (NOT agent reasoning)

```python
# This is just Python code, not agent code
def detect_suspicious_patterns(windows_data):
    # Function logic - not agent reasoning
    for window in windows:
        if size > threshold:
            return spoofing_detected
    return results

# Agent calls it as a tool
monitor_agent = Agent(tools=[detect_suspicious_patterns])
```

**Problem:** Everything is predefined functions. Agent doesn't reason.

---

### v2: Embedded Knowledge-Based (Agent reasoning)

```python
# Knowledge base embedded in agent
class KnowledgeBase:
    def detect_spoofing(self, window_events):
        # Agent reasoning happens here
        for event in events:
            # STEP 1: Check size
            if size < threshold:
                continue
            
            # STEP 2: Check cancellation
            cancel_found = check_cancellation(event)
            if not cancel_found:
                continue
            
            # STEP 3: Check price movement
            price_moved = check_price_movement(event)
            if not price_moved:
                continue
            
            # STEP 4: Calculate confidence
            confidence = calculate_confidence(...)
            
            # STEP 5: Agent decision
            if confidence >= threshold:
                flag_as_suspicious()

class AdvancedMonitorAgent:
    def __init__(self):
        self.knowledge_base = KnowledgeBase()  # EMBEDDED!
    
    def analyze_patterns(self, window_data):
        # Agent uses embedded knowledge
        result = self.knowledge_base.detect_spoofing(window_data)
        return result
    
    def receive_feedback(self, feedback):
        # Agent learns!
        self.knowledge_base.improve_from_feedback(feedback)

# Agent has knowledge base
agent = AdvancedMonitorAgent()  # Knowledge embedded
```

**Benefit:** Agent HAS knowledge, agent REASONS, agent LEARNS.

---

## Knowledge Base Structure (v2)

Simple, straightforward design:

```python
class KnowledgeBase:
    
    def __init__(self):
        # SPOOFING RULES - stored as agent data
        self.spoofing_rules = {
            "size_threshold": 3.0,        # Multiplier
            "cancel_window": 5,           # Events
            "min_price_move": 0.01,       # Dollar amount
            "confidence_threshold": 0.70, # 70% confidence needed
        }
        
        # LAYERING RULES - stored as agent data
        self.layering_rules = {
            "min_orders": 3,
            "size_threshold": 3.0,
            "price_spread": 0.02,
            "confidence_threshold": 0.65,
        }
        
        # LEARNING HISTORY - agent memory
        self.learning_history = {
            "detections": [],  # Past detections
            "rule_updates": [], # Rule changes
            "true_positives": 0,
            "false_positives": 0,
        }
```

---

## Detection Example (v2)

### How Spoofing Detection Works

```python
def detect_spoofing(self, window_events):
    # AGENT REASONING
    
    for event in window_events:
        # REASONING STEP 1: Is this order large?
        if order_qty < size_threshold:
            continue  # No, skip
        
        # REASONING STEP 2: Is it canceled quickly?
        cancel_found = look_for_cancellation_in_next_5_events(event)
        if not cancel_found:
            continue  # No, skip
        
        # REASONING STEP 3: Did price move?
        price_moved = check_for_price_movement(event)
        if not price_moved:
            continue  # No, skip
        
        # REASONING STEP 4: Calculate confidence (multi-factor)
        size_score = 0.85      # Large order factor
        timing_score = 0.95    # Quick cancellation factor
        price_score = 0.70     # Price movement factor
        repeat_score = 0.50    # Repeat offender factor
        
        confidence = (0.30 * size_score + 
                     0.30 * timing_score + 
                     0.20 * price_score + 
                     0.20 * repeat_score)
        # confidence = 0.78
        
        # REASONING STEP 5: Make agent decision
        if confidence >= self.spoofing_rules["confidence_threshold"]:  # 0.70
            flag_as_spoofing(order_id, confidence, reasoning)
```

---

## Learning Example (v2)

### How Agent Learns from Feedback

```python
# Initial detection
detection = agent.analyze_patterns(window_events)
# Returns: confidence 0.72 for order_id 1001

# Orchestrator validates
feedback = {
    "detection_id": "SPOOF_0_5",
    "was_correct": False,  # FALSE POSITIVE!
    "pattern_type": "spoofing"
}

# Agent receives feedback and learns
agent.receive_feedback(feedback)

# Inside receive_feedback:
def receive_feedback(self, feedback):
    if not feedback["was_correct"]:
        # FALSE POSITIVE - make rules stricter
        self.spoofing_rules["size_threshold"] *= 1.1  # Was 3.0, now 3.3
        self.spoofing_rules["confidence_threshold"] += 0.03  # Was 0.70, now 0.73
        
        # Record the update
        self.learning_history["rule_updates"].append({
            "rule": "size_threshold",
            "old": 3.0,
            "new": 3.3,
            "reason": "False positive - need bigger orders"
        })

# Next detection uses stricter rules
# Same order that got 0.72 confidence before will now get lower score
# because size_threshold increased from 3.0 to 3.3
```

---

## Using the Agent

### Simple Usage

```python
from agents.monitor_agent2 import get_monitor_agent_instance
from agents.orchestrator_agent2 import send_feedback_to_monitor_agent

# Get agent instance (with embedded knowledge base)
agent = get_monitor_agent_instance()

# Detect patterns
window_events = [...] # Events from one window
result = agent.analyze_patterns(window_events)
detections = result["patterns_detected"]

# Later: Receive feedback from orchestrator
feedback_report = {
    "alerts": [
        {
            "detection_id": "SPOOF_0_5",
            "was_correct": True,  # Or False
            "pattern_type": "spoofing"
        }
    ]
}

# Send feedback to agent (agent learns)
send_feedback_to_monitor_agent(agent, feedback_report)

# Check agent's learning progress
status = agent.get_status()
print(f"Accuracy: {status['learning_stats']['accuracy']:.1%}")
print(f"Rule updates made: {status['learning_stats']['rule_updates_made']}")
```

---

## Why This is Better Agent Design

### v1 Problems:
- Agent just calls tools → not real agent reasoning
- Detection logic in functions → not in agent
- No knowledge in agent → can't reason
- No learning → same mistakes repeated
- Can't improve → static forever

### v2 Benefits:
- Agent HAS knowledge (embedded in agent)
- Agent REASONS (applies knowledge to data)
- Agent LEARNS (improves from feedback)
- Agent EXPLAINS (shows confidence factors)
- Agent IMPROVES (rules adapt dynamically)

---

## Summary

**Monitor Agent v2 Philosophy:**

> The agent should not just call tools that do detection.
> The agent should HAVE a knowledge base and REASON about patterns.
> The agent should LEARN from feedback and IMPROVE over time.
> This is what makes it a true AGENT, not just a function caller.
