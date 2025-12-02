"""
Market Surveillance System - Clean Implementation
Detects spoofing and layering with DYNAMIC thresholds
Properly handles sliding windows across full dataset
Collects evidence ONLY for flagged events
Calculates price impact correctly
"""

import json
import os
import statistics
from crewai import Agent, Task, Crew
from crewai.tools import tool
from config_llm import gemini_llm

SLIDING_WINDOW_SIZE = 25

# Global variables to store data
ALL_EVENTS = []
FLAGGED_WINDOWS = []


# ============================================================================
# LOAD CSV
# ============================================================================

def load_csv_to_memory(csv_path: str = "datasets/sample_dataset.csv") -> list:
    """Load CSV and clean inline comments."""
    try:
        if not os.path.isabs(csv_path):
            csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), csv_path)
        
        with open(csv_path, 'r') as f:
            lines = f.readlines()
        
        # Remove inline comments (text after <--)
        cleaned_lines = []
        for line in lines:
            if '<--' in line:
                line = line.split('<--')[0].rstrip() + '\n'
            cleaned_lines.append(line)
        
        import io
        import pandas as pd
        
        df = pd.read_csv(io.StringIO(''.join(cleaned_lines)))
        
        # Convert numeric columns
        numeric_cols = ['size', 'price', 'ask_price1', 'ask_size1', 'bid_price1', 'bid_size1', 'order_id']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        print(f"✓ CSV Loaded: {len(df)} rows, {len(df.columns)} columns")
        return df.to_dict(orient="records")
    except Exception as e:
        print(f"✗ Error loading CSV: {e}")
        return []


# ============================================================================
# DETECTION FUNCTIONS - SIMPLIFIED WITH DYNAMIC THRESHOLDS
# ============================================================================

def detect_spoofing_in_window(window: dict) -> dict:
    """
    Detect spoofing: Large sell order submitted, quickly cancelled, price rises
    
    Dynamic thresholds CALCULATED INLINE:
    - Size: max(median_size * 3, best_bid_size * 1.5)
    - Price move: max(0.01, best_ask - best_bid * 0.5)
    - Cancellation: within 5 events
    """
    events = window.get("events", [])
    if not events:
        return {"alerts": [], "threshold_info": {}}
    
    # Calculate market metrics INLINE
    sell_sizes = [float(e.get("size", 0)) for e in events 
                  if e.get("type") == "Submission" and e.get("direction") == "Sell" and float(e.get("size", 0)) > 0]
    median_sell_size = statistics.median(sell_sizes) if sell_sizes else 100.0
    
    bid_sizes = [float(e.get("bid_size1", 0)) for e in events if float(e.get("bid_size1", 0)) > 0]
    best_bid_size = max(bid_sizes) if bid_sizes else 100.0
    
    ask_prices = [float(e.get("ask_price1", 0)) for e in events if float(e.get("ask_price1", 0)) > 0]
    bid_prices = [float(e.get("bid_price1", 0)) for e in events if float(e.get("bid_price1", 0)) > 0]
    
    # Calculate dynamic thresholds
    size_threshold = max(median_sell_size * 3, best_bid_size * 1.5)
    
    # Price move threshold based on average spread
    spreads = [ask_prices[i] - bid_prices[i] for i in range(min(len(ask_prices), len(bid_prices))) if ask_prices[i] > 0 and bid_prices[i] > 0]
    avg_spread = statistics.mean(spreads) if spreads else 0.05
    price_move_threshold = max(0.01, avg_spread * 0.5)
    
    # Detection logic
    alerts = []
    for i, event in enumerate(events):
        if event.get("type") == "Submission" and event.get("direction") == "Sell":
            size = float(event.get("size", 0))
            
            # Rule 1: Check if size is large
            if size >= size_threshold:
                order_id = event.get("order_id")
                price_before = float(event.get("ask_price1", 0))
                
                # Rule 2: Look for cancellation within 5 events
                cancel_idx = None
                for j in range(i + 1, min(i + 6, len(events))):
                    if (events[j].get("type") in ["Delete", "Cancellation"] and 
                        events[j].get("order_id") == order_id):
                        cancel_idx = j
                        break
                
                if cancel_idx is not None:
                    # Rule 3: Check for price move after cancellation
                    price_after = float(events[cancel_idx].get("ask_price1", 0))
                    price_move = price_after - price_before
                    
                    if price_move >= price_move_threshold:
                        alerts.append({
                            "order_id": order_id,
                            "size": size,
                            "sub_idx": i,
                            "cancel_idx": cancel_idx,
                            "price_before": price_before,
                            "price_after": price_after,
                            "price_move": price_move
                        })
    
    return {
        "alerts": alerts,
        "threshold_info": {
            "size_threshold": size_threshold,
            "price_move_threshold": price_move_threshold,
            "median_sell_size": median_sell_size,
            "best_bid_size": best_bid_size,
            "avg_spread": avg_spread
        }
    }


def detect_layering_in_window(window: dict) -> dict:
    """
    Detect layering: Multiple sell orders at different prices, all cancelled, price rises
    
    Dynamic thresholds CALCULATED INLINE:
    - Min orders: 3
    - Aggregate size: max(median_size * 3, best_bid_size * 1.5)
    - Price move: max(0.01, spread * 0.4)
    """
    events = window.get("events", [])
    if not events:
        return {"alerts": [], "threshold_info": {}}
    
    # Calculate market metrics INLINE
    sell_sizes = [float(e.get("size", 0)) for e in events 
                  if e.get("type") == "Submission" and e.get("direction") == "Sell" and float(e.get("size", 0)) > 0]
    median_sell_size = statistics.median(sell_sizes) if sell_sizes else 100.0
    
    bid_sizes = [float(e.get("bid_size1", 0)) for e in events if float(e.get("bid_size1", 0)) > 0]
    best_bid_size = max(bid_sizes) if bid_sizes else 100.0
    
    ask_prices = [float(e.get("ask_price1", 0)) for e in events if float(e.get("ask_price1", 0)) > 0]
    bid_prices = [float(e.get("bid_price1", 0)) for e in events if float(e.get("bid_price1", 0)) > 0]
    
    # Calculate dynamic thresholds
    agg_size_threshold = max(median_sell_size * 3, best_bid_size * 1.5)
    spreads = [ask_prices[i] - bid_prices[i] for i in range(min(len(ask_prices), len(bid_prices))) if ask_prices[i] > 0 and bid_prices[i] > 0]
    avg_spread = statistics.mean(spreads) if spreads else 0.05
    price_move_threshold = max(0.01, avg_spread * 0.4)
    
    # Detection logic
    alerts = []
    sell_submissions = [(i, e) for i, e in enumerate(events) 
                       if e.get("type") == "Submission" and e.get("direction") == "Sell"]
    
    if len(sell_submissions) >= 3:
        # Check consecutive clusters of 3+ submissions
        for start_idx in range(len(sell_submissions) - 2):
            cluster = sell_submissions[start_idx:start_idx + 3]
            sub_indices = [idx for idx, _ in cluster]
            agg_size = sum(float(e.get("size", 0)) for _, e in cluster)
            
            # Rule 1: Check aggregate size
            if agg_size >= agg_size_threshold:
                order_ids = {e.get("order_id") for _, e in cluster}
                
                # Rule 2: Find all cancellations of these orders
                cancel_indices = [i for i, e in enumerate(events)
                                 if e.get("type") in ["Delete", "Cancellation"] and 
                                    e.get("order_id") in order_ids]
                
                # Rule 3: Check if at least 3 were cancelled
                if len(cancel_indices) >= 3:
                    price_before = float(cluster[0][1].get("ask_price1", 0))
                    price_after = float(events[max(cancel_indices)].get("ask_price1", 0))
                    price_move = price_after - price_before
                    
                    # Rule 4: Check price move
                    if price_move >= price_move_threshold:
                        alerts.append({
                            "order_ids": list(order_ids),
                            "sub_indices": sub_indices,
                            "cancel_indices": cancel_indices,
                            "aggregate_size": agg_size,
                            "price_before": price_before,
                            "price_after": price_after,
                            "price_move": price_move
                        })
    
    return {
        "alerts": alerts,
        "threshold_info": {
            "agg_size_threshold": agg_size_threshold,
            "price_move_threshold": price_move_threshold,
            "median_sell_size": median_sell_size,
            "best_bid_size": best_bid_size,
            "avg_spread": avg_spread
        }
    }


# ============================================================================
# TOOLS FOR AGENTS
# ============================================================================

@tool
def load_and_process_csv() -> str:
    """Load CSV and create sliding windows for the entire dataset."""
    global ALL_EVENTS
    
    try:
        ALL_EVENTS = load_csv_to_memory("datasets/sample_dataset.csv")
        
        if not ALL_EVENTS:
            return json.dumps({"status": "error", "message": "No events loaded"})
        
        # Create sliding windows across ENTIRE dataset
        windows = []
        for i in range(0, len(ALL_EVENTS), SLIDING_WINDOW_SIZE):
            window = ALL_EVENTS[i : i + SLIDING_WINDOW_SIZE]
            if window:
                windows.append({
                    "window_id": len(windows),
                    "start_idx": i,
                    "end_idx": min(i + SLIDING_WINDOW_SIZE, len(ALL_EVENTS)),
                    "events": window
                })
        
        print(f"✓ Created {len(windows)} windows from {len(ALL_EVENTS)} events")
        return json.dumps({
            "status": "success",
            "total_events": len(ALL_EVENTS),
            "total_windows": len(windows),
            "windows": windows
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@tool
def detect_patterns_in_all_windows(windows_json: str) -> str:
    """Detect spoofing and layering in ALL windows."""
    global FLAGGED_WINDOWS
    
    try:
        data = json.loads(windows_json)
        windows = data.get("windows", [])
        
        FLAGGED_WINDOWS = []
        
        for window in windows:
            spoof_result = detect_spoofing_in_window(window)
            layer_result = detect_layering_in_window(window)
            
            # Flag window if spoofing detected
            if spoof_result["alerts"]:
                FLAGGED_WINDOWS.append({
                    "window_id": window["window_id"],
                    "start_idx": window["start_idx"],
                    "end_idx": window["end_idx"],
                    "pattern": "spoofing",
                    "alerts": spoof_result["alerts"],
                    "threshold_info": spoof_result["threshold_info"]
                })
                print(f"  ⚠ SPOOFING detected in window {window['window_id']}: {len(spoof_result['alerts'])} alerts")
            
            # Flag window if layering detected
            if layer_result["alerts"]:
                FLAGGED_WINDOWS.append({
                    "window_id": window["window_id"],
                    "start_idx": window["start_idx"],
                    "end_idx": window["end_idx"],
                    "pattern": "layering",
                    "alerts": layer_result["alerts"],
                    "threshold_info": layer_result["threshold_info"]
                })
                print(f"  ⚠ LAYERING detected in window {window['window_id']}: {len(layer_result['alerts'])} alerts")
        
        print(f"✓ Pattern Detection Complete: {len(FLAGGED_WINDOWS)} flagged windows")
        return json.dumps({
            "status": "success",
            "flagged_windows": FLAGGED_WINDOWS,
            "total_flagged": len(FLAGGED_WINDOWS)
        })
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return json.dumps({"status": "error", "message": str(e)})


@tool
def extract_flagged_events() -> str:
    """Extract ONLY events from flagged indices (not entire dataset)."""
    global FLAGGED_WINDOWS, ALL_EVENTS
    
    try:
        evidence_report = []
        
        for flagged in FLAGGED_WINDOWS:
            window_id = flagged["window_id"]
            pattern = flagged["pattern"]
            start_idx = flagged["start_idx"]
            end_idx = flagged["end_idx"]
            alerts = flagged["alerts"]
            
            # Get ONLY the window events (25 rows max)
            window_events = ALL_EVENTS[start_idx:end_idx]
            
            # Extract ONLY the flagged events from this window
            flagged_event_indices = []
            flagged_events = []
            
            if pattern == "spoofing":
                flagged_event_indices = list(set([a["sub_idx"] for a in alerts] + [a["cancel_idx"] for a in alerts]))
            elif pattern == "layering":
                flagged_event_indices = list(set(sum([a["sub_indices"] for a in alerts], []) + sum([a["cancel_indices"] for a in alerts], [])))
            
            # Get the actual event details
            for idx in sorted(flagged_event_indices):
                if idx < len(window_events):
                    flagged_events.append(window_events[idx])
            
            evidence_report.append({
                "window_id": window_id,
                "pattern": pattern,
                "window_size": len(window_events),
                "flagged_event_count": len(flagged_events),
                "flagged_events": flagged_events,  # ONLY flagged events, not all 25
                "all_window_events": window_events,  # For context
                "alerts": alerts,
                "threshold_info": flagged["threshold_info"]
            })
            
            print(f"✓ Evidence extracted for window {window_id}: {len(flagged_events)} flagged events")
        
        return json.dumps({
            "status": "success",
            "evidence_report": evidence_report,
            "total_windows": len(evidence_report)
        })
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return json.dumps({"status": "error", "message": str(e)})


def calculate_vwap(events: list) -> float:
    """Calculate Volume-Weighted Average Price."""
    if not events:
        return 0.0
    
    total_pv = 0.0
    total_v = 0.0
    
    for event in events:
        try:
            price = float(event.get("price", event.get("ask_price1", 0)))
            volume = float(event.get("size", 0))
            if price > 0 and volume > 0:
                total_pv += price * volume
                total_v += volume
        except (ValueError, TypeError):
            continue
    
    return total_pv / total_v if total_v > 0 else 0.0


@tool
def calculate_market_impact(evidence_json: str) -> str:
    """Calculate price impact ONLY for flagged events."""
    try:
        data = json.loads(evidence_json)
        evidence_reports = data.get("evidence_report", [])
        
        impact_analysis = []
        
        for report in evidence_reports:
            window_id = report["window_id"]
            pattern = report["pattern"]
            flagged_events = report.get("flagged_events", [])
            all_window_events = report.get("all_window_events", [])
            alerts = report.get("alerts", [])
            
            if not flagged_events or not alerts:
                continue
            
            # Calculate VWAP: before manipulation (first half), after (second half)
            mid_point = len(all_window_events) // 2
            vwap_before = calculate_vwap(all_window_events[:mid_point])
            vwap_after = calculate_vwap(all_window_events[mid_point:])
            
            # Get bid-ask spread
            if all_window_events:
                spread_before = float(all_window_events[0].get("ask_price1", 0)) - float(all_window_events[0].get("bid_price1", 0))
                spread_after = float(all_window_events[-1].get("ask_price1", 0)) - float(all_window_events[-1].get("bid_price1", 0))
            else:
                spread_before = spread_after = 0.0
            
            # Calculate impact
            price_impact_pct = ((vwap_after - vwap_before) / vwap_before * 100) if vwap_before > 0 else 0
            spread_change = spread_after - spread_before
            is_significant = abs(price_impact_pct) > 0.05 or abs(spread_change) > 0.01
            risk_score = min(10, abs(price_impact_pct) * 10 + abs(spread_change) * 10)
            
            impact_analysis.append({
                "window_id": window_id,
                "pattern": pattern,
                "vwap_before": round(vwap_before, 4),
                "vwap_after": round(vwap_after, 4),
                "price_impact_pct": round(price_impact_pct, 4),
                "spread_before": round(spread_before, 4),
                "spread_after": round(spread_after, 4),
                "spread_change": round(spread_change, 4),
                "is_significant": is_significant,
                "risk_score": round(risk_score, 2),
                "flagged_event_count": len(flagged_events)
            })
            
            print(f"✓ Market impact calculated for window {window_id}: risk_score={round(risk_score, 2)}")
        
        print(f"✓ Price Impact Analysis Complete: {len(impact_analysis)} reports")
        return json.dumps({
            "status": "success",
            "impact_analysis": impact_analysis
        })
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return json.dumps({"status": "error", "message": str(e)})


@tool
def validate_and_alert(impact_json: str) -> str:
    """Validate findings and generate final alerts."""
    try:
        data = json.loads(impact_json)
        analysis = data.get("impact_analysis", [])
        
        final_alerts = []
        
        for item in analysis:
            window_id = item["window_id"]
            pattern = item["pattern"]
            risk_score = item["risk_score"]
            is_significant = item["is_significant"]
            
            # Validation
            rules = {
                "pattern_valid": pattern in ["spoofing", "layering"],
                "impact_significant": is_significant,
                "risk_elevated": risk_score > 3.0
            }
            
            rules_passed = sum(1 for v in rules.values() if v)
            confidence = rules_passed / len(rules)
            
            # Thresholds
            threshold = 0.75 if pattern == "spoofing" else 0.70
            
            if confidence >= threshold:
                status = "CONFIRMED"
                if risk_score > 6.0:
                    recommendation = "ESCALATE"
                elif risk_score > 3.0:
                    recommendation = "ALERT"
                else:
                    recommendation = "MONITOR"
            else:
                status = "REJECTED"
                recommendation = "IGNORE"
            
            final_alerts.append({
                "alert_id": f"ALERT_{window_id}_{pattern.upper()}",
                "window_id": window_id,
                "pattern": pattern,
                "status": status,
                "confidence": round(confidence, 2),
                "risk_score": risk_score,
                "recommendation": recommendation
            })
            
            print(f"  ✓ {status}: Window {window_id} - {pattern} (confidence={round(confidence, 2)}, risk={risk_score})")
        
        confirmed = sum(1 for a in final_alerts if a["status"] == "CONFIRMED")
        print(f"✓ Alert Validation Complete: {confirmed}/{len(final_alerts)} CONFIRMED")
        
        return json.dumps({
            "status": "success",
            "alerts": final_alerts,
            "total_alerts": len(final_alerts),
            "confirmed_alerts": confirmed
        })
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return json.dumps({"status": "error", "message": str(e)})


# ============================================================================
# AGENTS AND TASKS
# ============================================================================

monitor_agent = Agent(
    role="Monitor Agent",
    goal="Load dataset and detect suspicious patterns in sliding windows",
    backstory="Expert market analyst scanning for manipulation",
    tools=[load_and_process_csv, detect_patterns_in_all_windows],
    llm=gemini_llm,
    verbose=True
)

evidence_agent = Agent(
    role="Evidence Collector Agent",
    goal="Extract flagged event details for investigation",
    backstory="Forensic analyst collecting evidence",
    tools=[extract_flagged_events],
    llm=gemini_llm,
    verbose=True
)

liquidity_agent = Agent(
    role="Liquidity Agent",
    goal="Calculate market impact of suspicious activity",
    backstory="Quantitative analyst assessing market effects",
    tools=[calculate_market_impact],
    llm=gemini_llm,
    verbose=True
)

orchestrator_agent = Agent(
    role="Orchestrator Agent",
    goal="Validate findings and generate final alert report",
    backstory="Chief Risk Officer approving alerts",
    tools=[validate_and_alert],
    llm=gemini_llm,
    verbose=True
)

# Tasks
monitor_task = Task(
    description="Load the full CSV dataset. Process it in 25-row sliding windows across the entire dataset. Detect spoofing and layering patterns in each window. Return flagged windows with pattern type and confidence scores.",
    expected_output="JSON with all flagged windows and detection details",
    agent=monitor_agent
)

evidence_task = Task(
    description="For each flagged window from Monitor Agent, extract ONLY the flagged event indices. Do not extract entire dataset. Return structured evidence reports with flagged events and context.",
    expected_output="JSON with evidence reports containing only flagged events",
    agent=evidence_agent
)

liquidity_task = Task(
    description="Calculate VWAP before and after manipulation for flagged windows. Compute spread changes and price impact. Assign risk scores.",
    expected_output="JSON with price impact analysis and risk scores for each window",
    agent=liquidity_agent
)

orchestrator_task = Task(
    description="Validate the impact analysis. Check if patterns are significant enough. Generate final alerts with CONFIRMED/REJECTED status and recommendations (ESCALATE/ALERT/IGNORE).",
    expected_output="JSON with final validated alerts and recommendations",
    agent=orchestrator_agent
)


# ============================================================================
# EXECUTION
# ============================================================================

if __name__ == "__main__":
    print("=" * 100)
    print("MARKET SURVEILLANCE SYSTEM - CLEAN IMPLEMENTATION")
    print("=" * 100)
    print("\nConfiguration:")
    print(f"  Sliding Window Size: {SLIDING_WINDOW_SIZE} rows")
    print("  Spoofing: Large order + quick cancel + price rise")
    print("  Layering: 3+ orders + coordinated cancels + price rise")
    print("  Dynamic Thresholds: Computed per window based on market microstructure")
    print("\n" + "=" * 100 + "\n")
    
    try:
        crew = Crew(
            agents=[monitor_agent, evidence_agent, liquidity_agent, orchestrator_agent],
            tasks=[monitor_task, evidence_task, liquidity_task, orchestrator_task],
            verbose=True
        )
        
        result = crew.kickoff()
        
        print("\n" + "=" * 100)
        print("SURVEILLANCE COMPLETE")
        print("=" * 100)
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
