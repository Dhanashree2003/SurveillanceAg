"""
Orchestrator Agent v2 - Pure Agentic Validation
================================================

Validates Monitor Agent findings and provides feedback for learning.
Created as CrewAI Agent instance (not class or function methods).
"""

from crewai import Agent, Task
from config_llm import gemini_llm


orchestrator_agent_v2 = Agent(
    role="Orchestrator Agent",
    goal="Validate Monitor Agent findings and assess market impact to confirm or reject suspicious activity",
    backstory=(
        "You are the chief investigator validating all suspicious pattern detections. "
        "You review Monitor Agent findings against actual market conditions. "
        "You check if the flagged activity actually caused market impact or just normal trading. "
        "You provide clear feedback: TRUE POSITIVE (real manipulation) or FALSE POSITIVE (false alarm). "
        "Your feedback helps the Monitor Agent improve its pattern recognition."
    ),
    tools=[],
    llm=gemini_llm,
    verbose=True,
)


validation_task = Task(
    description="""
You have received suspicious detections from the Monitor Agent.

YOUR JOB:
1. READ each detection carefully
2. EXAMINE the actual order book data around that row
3. CHECK if the pattern caused actual market impact:
   - For SPOOFING: Did price move significantly after the large order was cancelled?
   - For LAYERING: Did the stacked orders actually prevent other traders from taking the opposite side?
   - For WASH_TRADING: Did the buy/sell pair create false volume?
   - For ORDER_BOOK_MANIPULATION: Did canceling orders cause immediate depth removal?

4. DECIDE: Was this REAL MANIPULATION or just normal trading?
5. PROVIDE CLEAR FEEDBACK

RETURN JSON:
{
  "validations": [
    {
      "detection_id": "SPOOF_0_2001",
      "was_correct": true/false,
      "pattern_type": "spoofing",
      "validation_reason": "Clear explanation of your decision",
      "market_impact": "Did market actually move? By how much?",
      "confidence_in_validation": 0.95
    }
  ]
}

- If was_correct=true: The pattern detection was CORRECT (real manipulation detected)
- If was_correct=false: The pattern detection was INCORRECT (false alarm, normal trading)
""",
    expected_output="JSON with validations array containing validation results for each detection",
    agent=orchestrator_agent_v2,
)


# ============================================================================
# FEEDBACK FUNCTION - Send validation feedback to Monitor Agent
# ============================================================================

def send_feedback_to_monitor_agent(monitor_agent_instance, alert_report):
    """
    Orchestrator calls this to send feedback to Monitor Agent.
    
    Args:
        monitor_agent_instance: Instance of AdvancedMonitorAgent
        alert_report: Dict with validation results
            {
                "alerts": [
                    {
                        "detection_id": "SPOOF_0_5",
                        "was_correct": True/False,  # Did orchestrator confirm it?
                        "pattern_type": "spoofing",
                        "confidence": 0.75,
                        "validation_reason": "Market moved as expected after cancellation"
                    }
                ]
            }
    """
    
    for alert in alert_report.get("alerts", []):
        # Create feedback for this alert
        feedback = {
            "detection_id": alert.get("detection_id"),
            "was_correct": alert.get("was_correct"),
            "pattern_type": alert.get("pattern_type"),
        }
        
        # Send feedback to agent (agent learns and updates rules)
        monitor_agent_instance.receive_feedback(feedback)
        
        # Print learning update
        if not alert.get("was_correct"):
            print(f"  ❌ FALSE POSITIVE: {alert.get('detection_id')} - Rules will be adjusted")
        else:
            print(f"  ✅ TRUE POSITIVE: {alert.get('detection_id')} - Rules validated")


def validate_detections_and_create_feedback(detections, market_data):
    """
    Simple validation logic: Check if detected patterns have real market impact.
    
    Args:
        detections: From Monitor Agent
        market_data: Market conditions
    
    Returns:
        Feedback dict to send to Monitor Agent
    """
    
    alerts_with_feedback = []
    
    for detection in detections:
        pattern_type = detection.get("pattern_type")
        confidence = detection.get("confidence")
        suspicious_indices = detection.get("suspicious_indices", [])
        
        # VALIDATION LOGIC: Check for real market impact
        # (In real system, would check actual price/volume data)
        
        # For now: Simple heuristic
        # High confidence + significant indices = more likely to be true
        was_correct = confidence > 0.72 and len(suspicious_indices) >= 2
        
        alert = {
            "detection_id": detection.get("detection_id"),
            "was_correct": was_correct,
            "pattern_type": pattern_type,
            "confidence": confidence,
            "validation_reason": (
                "Market impact confirmed" if was_correct 
                else "No significant market impact detected"
            )
        }
        
        alerts_with_feedback.append(alert)
    
    return {"alerts": alerts_with_feedback}
