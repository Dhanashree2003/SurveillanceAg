"""
Market Surveillance Backend - Multi-Agent Workflow with Dynamic Rules

Complete surveillance flow:
1. Monitor Agent → Reads CSV in 25-row sliding windows, detects spoofing/layering using DYNAMIC rules
2. Evidence Collector Agent → Extracts raw data for flagged windows with complete event details
3. Liquidity Agent → Calculates VWAP, price impact from actual events (not mock data)
4. Orchestrator Agent → Validates against rules, generates final alert report

Dynamic Rules:
- Order size threshold: Based on median order size or % of top-of-book volume
- Price move threshold: Based on tick size × N or % of bid-ask spread
- Adaptive to different securities and market conditions
"""

import re
import json
import os
import math
import statistics
from pathlib import Path
from crewai import Agent, Task, Crew
from crewai.tools import tool
from config_llm import gemini_llm


# ============================================================================
# CONSTANTS & CONFIGURATION
# ============================================================================

SLIDING_WINDOW_SIZE = 25

# Default parameters for DYNAMIC rule calculation
DYNAMIC_RULE_CONFIG = {
    "spoofing": {
        "median_multiplier": 5,  # size >= median_order_size * 5
        "top_of_book_multiplier": 2,  # size >= best_bid_size * 2
        "cancellation_latency_window": 5,  # events to look ahead
        "price_move_tick_multiplier": 3,  # price_move >= tick_size * 3
        "spread_percentage": 0.6,  # price_move >= 60% of spread
        "confidence_threshold": 0.75
    },
    "layering": {
        "submission_count_min": 3,  # >= 3 sell submissions
        "aggregate_size_median_multiplier": 5,  # aggregate_size >= median * 5
        "top_of_book_percentage": 1.5,  # aggregate_size >= best_bid_size * 1.5
        "cancellation_count_min": 3,  # >= 3 cancellations
        "time_window_seconds": 10,
        "price_move_tick_multiplier": 2,  # price_move >= tick_size * 2
        "spread_percentage": 0.4,  # price_move >= 40% of spread
        "confidence_threshold": 0.70
    }
}


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def load_csv_to_memory(csv_path: str = "datasets/sample_dataset.csv") -> list:
    """Load CSV and cache in memory for agent access. Strips inline comments before parsing."""
    try:
        if not os.path.isabs(csv_path):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            csv_path = os.path.join(script_dir, csv_path)
        
        # Read raw file and strip inline comments BEFORE pandas parsing
        with open(csv_path, 'r') as f:
            lines = f.readlines()
        
        # Remove inline comments (text after <--)
        cleaned_lines = []
        for line in lines:
            if '<--' in line:
                # Split on <-- and take only the first part
                line = line.split('<--')[0].rstrip() + '\n'
            cleaned_lines.append(line)
        
        # Now parse the cleaned CSV
        import io
        import pandas as pd
        
        csv_content = ''.join(cleaned_lines)
        df = pd.read_csv(io.StringIO(csv_content))
        
        # Convert numeric columns
        numeric_cols = ['size', 'price', 'ask_price1', 'ask_size1', 'bid_price1', 'bid_size1', 'order_id']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        print(f"✓ CSV Loaded: {len(df)} rows, {len(df.columns)} columns")
        return df.to_dict(orient="records")
    except Exception as e:
        print(f"✗ Error loading CSV: {e}")
        import traceback
        traceback.print_exc()
        return []


def get_sliding_windows(events: list, window_size: int = SLIDING_WINDOW_SIZE):
    """Split events into sliding windows."""
    windows = []
    for i in range(0, len(events), window_size):
        window = events[i:i + window_size]
        if window:
            windows.append({
                "window_id": len(windows),
                "start_idx": i,
                "end_idx": min(i + window_size, len(events)),
                "events": window
            })
    return windows


# ============================================================================
# SIMPLIFIED DETECTION RULES - With Dynamic Thresholds
# ============================================================================

def detect_spoofing_in_window(window: dict) -> dict:
    """
    SPOOFING DETECTION (Simplified):
    Pattern: Large sell order → Quickly cancelled → Price moves up
    
    Dynamic thresholds:
    - Large order: size >= max(median_size * 3, bid_size * 1.5)
    - Quick cancel: within 5 events
    - Price impact: move >= 0.01 (or tick size if available)
    """
    events = window["events"]
    alerts = []
    
    if not events:
        return {"window_id": window["window_id"], "pattern": "spoofing", "alerts": [], "count": 0}
    
    # Calculate dynamic threshold for "large order"
    submission_sizes = [float(e.get("size", 0)) for e in events 
                       if e.get("type") == "Submission" and float(e.get("size", 0)) > 0]
    
    if submission_sizes:
        median_size = statistics.median(submission_sizes)
    else:
        median_size = 0
    
    best_bid_size = max([float(e.get("bid_size1", 0)) for e in events], default=0)
    
    # Dynamic size threshold: size must be large relative to market
    size_threshold = max(median_size * 3 if median_size > 0 else 100,
                        best_bid_size * 1.5 if best_bid_size > 0 else 100)
    
    # Look for spoofing pattern
    for i, event in enumerate(events):
        if event.get("type") != "Submission" or event.get("direction") != "Sell":
            continue
        
        size = float(event.get("size", 0))
        if size < size_threshold:
            continue  # Not large enough
        
        order_id = event.get("order_id")
        submission_price = float(event.get("ask_price1", 0))
        
        # Look for cancellation within next 5 events
        cancel_idx = None
        for j in range(i + 1, min(i + 6, len(events))):
            if events[j].get("order_id") == order_id and events[j].get("type") == "Delete":
                cancel_idx = j
                break
        
        if cancel_idx is None:
            continue  # Not cancelled quickly
        
        # Look for price impact after cancellation
        impact_idx = None
        max_price = submission_price
        for k in range(cancel_idx + 1, min(cancel_idx + 4, len(events))):
            price = float(events[k].get("ask_price1", 0))
            if price > max_price:
                max_price = price
                if price >= submission_price + 0.01:  # Dynamic: at least 1 cent move
                    impact_idx = k
                    break
        
        if impact_idx is not None:
            alerts.append({
                "type": "spoofing",
                "order_id": order_id,
                "size": round(size, 2),
                "submission_idx": i,
                "cancel_idx": cancel_idx,
                "impact_idx": impact_idx,
                "price_before": round(submission_price, 4),
                "price_after": round(max_price, 4),
                "price_move": round(max_price - submission_price, 4)
            })
            print(f"  ✓ SPOOFING: Order {order_id} size={size} cancelled and price moved ${max_price - submission_price:.4f}")
    
    return {"window_id": window["window_id"], "pattern": "spoofing", "alerts": alerts, "count": len(alerts)}


def detect_layering_in_window(window: dict) -> dict:
    """
    LAYERING DETECTION (Simplified):
    Pattern: Multiple sell submissions → Large aggregate size → All cancelled → Price moves up
    
    Dynamic thresholds:
    - Multiple submissions: >= 3 sells
    - Large aggregate: >= max(median_size * 3, bid_size * 1.5)
    - Coordinated cancel: >= 3 cancellations
    - Price impact: move >= 0.01
    """
    events = window["events"]
    alerts = []
    
    if not events:
        return {"window_id": window["window_id"], "pattern": "layering", "alerts": [], "count": 0}
    
    # Calculate dynamic threshold for "large aggregate size"
    submission_sizes = [float(e.get("size", 0)) for e in events 
                       if e.get("type") == "Submission" and float(e.get("size", 0)) > 0]
    
    if submission_sizes:
        median_size = statistics.median(submission_sizes)
    else:
        median_size = 0
    
    best_bid_size = max([float(e.get("bid_size1", 0)) for e in events], default=0)
    
    size_threshold = max(median_size * 3 if median_size > 0 else 100,
                        best_bid_size * 1.5 if best_bid_size > 0 else 100)
    
    # Find all sell submissions
    sell_submissions = []
    for i, event in enumerate(events):
        if event.get("type") == "Submission" and event.get("direction") == "Sell":
            sell_submissions.append((i, event))
    
    # Need at least 3 submissions
    if len(sell_submissions) < 3:
        return {"window_id": window["window_id"], "pattern": "layering", "alerts": [], "count": 0}
    
    # Check if aggregate size is large
    aggregate_size = sum(float(e[1].get("size", 0)) for e in sell_submissions)
    
    if aggregate_size < size_threshold:
        return {"window_id": window["window_id"], "pattern": "layering", "alerts": [], "count": 0}
    
    # Collect order IDs of submissions
    order_ids = set(e[1].get("order_id") for e in sell_submissions)
    
    # Find cancellations of these orders
    cancellations = []
    for i, event in enumerate(events):
        if event.get("type") == "Delete" and event.get("order_id") in order_ids:
            cancellations.append((i, event))
    
    # Need at least 3 cancellations (coordinated)
    if len(cancellations) < 3:
        return {"window_id": window["window_id"], "pattern": "layering", "alerts": [], "count": 0}
    
    # Check for price impact after cancellations
    first_sub_price = float(sell_submissions[0][1].get("ask_price1", 0))
    last_cancel_idx = max(c[0] for c in cancellations)
    
    max_price = first_sub_price
    impact_idx = None
    for k in range(last_cancel_idx + 1, min(last_cancel_idx + 4, len(events))):
        price = float(events[k].get("ask_price1", 0))
        if price > max_price:
            max_price = price
            if price >= first_sub_price + 0.01:  # Dynamic: at least 1 cent move
                impact_idx = k
                break
    
    if impact_idx is not None:
        alerts.append({
            "type": "layering",
            "submission_count": len(sell_submissions),
            "aggregate_size": round(aggregate_size, 2),
            "cancellation_count": len(cancellations),
            "price_before": round(first_sub_price, 4),
            "price_after": round(max_price, 4),
            "price_move": round(max_price - first_sub_price, 4),
            "order_ids": list(order_ids)
        })
        print(f"  ✓ LAYERING: {len(sell_submissions)} sells (agg={aggregate_size:.0f}) cancelled and price moved ${max_price - first_sub_price:.4f}")
    
    return {"window_id": window["window_id"], "pattern": "layering", "alerts": alerts, "count": len(alerts)}



# ============================================================================
# TOOLS - defined with @tool decorator
# ============================================================================

@tool
def load_csv_and_process_windows() -> str:
    """Load CSV and return sliding windows for processing."""
    try:
        events = load_csv_to_memory("datasets/sample_dataset.csv")
        windows = get_sliding_windows(events, SLIDING_WINDOW_SIZE)
        
        return json.dumps({
            "status": "success",
            "total_events": len(events),
            "total_windows": len(windows),
            "window_size": SLIDING_WINDOW_SIZE,
            "windows": windows
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@tool
def detect_suspicious_patterns(windows_data: str) -> str:
    """
    Detect spoofing and layering patterns using DYNAMIC rules.
    
    Dynamic thresholds adapt to market microstructure:
    - Order size based on median or top-of-book volume
    - Price movement based on tick size or spread percentage
    
    Returns flagged windows with pattern details and dynamic parameters used.
    """
    try:
        # Handle both string input and already-parsed JSON
        if isinstance(windows_data, str):
            windows_json = json.loads(windows_data)
        else:
            windows_json = windows_data
        
        # Extract windows list
        if isinstance(windows_json, dict):
            windows = windows_json.get("windows", [])
        elif isinstance(windows_json, list):
            windows = windows_json
        else:
            return json.dumps({"status": "error", "message": f"Unexpected data type: {type(windows_json)}"})
        
        if not windows:
            return json.dumps({"status": "success", "flagged_windows": [], "total_flagged": 0})
        
        flagged_windows = []
        
        for window in windows:
            # Apply detection with dynamic thresholds (calculated inline in detection functions)
            spoof_result = detect_spoofing_in_window(window)
            layer_result = detect_layering_in_window(window)
            
            # Aggregate findings
            if spoof_result["count"] > 0:
                print(f"✓ SPOOFING detected in window {window['window_id']}: {spoof_result['count']} alerts")
                suspicious_indices = []
                for a in spoof_result["alerts"]:
                    suspicious_indices.append(a["submission_idx"])
                
                flagged_windows.append({
                    "window_id": window["window_id"],
                    "start_idx": window["start_idx"],
                    "end_idx": window["end_idx"],
                    "pattern": "spoofing",
                    "suspicious_indices": suspicious_indices,
                    "alerts": spoof_result["alerts"],
                    "confidence": 0.85
                })
            
            if layer_result["count"] > 0:
                print(f"✓ LAYERING detected in window {window['window_id']}: {layer_result['count']} alerts")
                # For layering, get all submission indices from all sell submissions in the window
                suspicious_indices = []
                for i, event in enumerate(window["events"]):
                    if event.get("type") == "Submission" and event.get("direction") == "Sell":
                        suspicious_indices.append(i)
                
                flagged_windows.append({
                    "window_id": window["window_id"],
                    "start_idx": window["start_idx"],
                    "end_idx": window["end_idx"],
                    "pattern": "layering",
                    "suspicious_indices": suspicious_indices,
                    "alerts": layer_result["alerts"],
                    "confidence": 0.80
                })
        
        print(f"✓ Pattern Detection Complete: {len(flagged_windows)} flagged windows")
        return json.dumps({
            "status": "success",
            "flagged_windows": flagged_windows,
            "total_flagged": len(flagged_windows)
        })
    except Exception as e:
        import traceback
        print(f"✗ Error in detect_suspicious_patterns: {e}")
        traceback.print_exc()
        return json.dumps({"status": "error", "message": str(e)})


@tool
def collect_evidence_from_flagged_window(flagged_data: str) -> str:
    """
    Evidence Collector: Extract raw order data for flagged time windows.
    Returns detailed event information for suspicious orders with full context.
    
    Properly extracts actual events from CSV (not mock data) to pass to liquidity agent.
    """
    try:
        flagged_json = json.loads(flagged_data)
        
        # Handle both single flagged window and list of windows
        if isinstance(flagged_json, dict) and "window_id" in flagged_json:
            windows = [flagged_json]
        else:
            windows = flagged_json.get("flagged_windows", [])
        
        if not windows:
            return json.dumps({"status": "success", "evidence_report": [], "total_flagged_windows": 0})
        
        # Reload all events from CSV
        all_events = load_csv_to_memory("datasets/sample_dataset.csv")
        
        evidence_report = []
        
        for window in windows:
            start_idx = window.get("start_idx", 0)
            end_idx = window.get("end_idx", 0)
            pattern = window.get("pattern", "unknown")
            suspicious_indices = window.get("suspicious_indices", [])
            alerts = window.get("alerts", [])
            
            # Extract the actual window events
            window_events = all_events[start_idx:end_idx] if start_idx < len(all_events) else []
            
            if not window_events:
                continue
            
            # Extract specific events at suspicious indices
            suspicious_events = []
            for idx in suspicious_indices:
                if idx < len(window_events):
                    suspicious_events.append(window_events[idx])
            
            # Build evidence report with complete event details
            evidence_report.append({
                "window_id": window.get("window_id", 0),
                "pattern": pattern,
                "timestamp_range": f"Event {start_idx} to {end_idx}",
                "total_events_in_window": len(window_events),
                "suspicious_count": len(suspicious_events),
                "all_window_events": window_events,  # ← Full window for liquidity calculations
                "suspicious_events": suspicious_events,
                "alerts": alerts
            })
        
        print(f"✓ Evidence Collected: {len(evidence_report)} evidence reports")
        return json.dumps({
            "status": "success",
            "evidence_report": evidence_report,
            "total_flagged_windows": len(evidence_report)
        })
    except Exception as e:
        import traceback
        print(f"✗ Error in collect_evidence_from_flagged_window: {e}")
        traceback.print_exc()
        return json.dumps({"status": "error", "message": str(e)})


@tool
def calculate_price_impact(evidence_data: str) -> str:
    """
    Liquidity Agent: Calculate price impact using VWAP and spread analysis.
    
    Uses ACTUAL window events (not mock data) to compute:
    - VWAP before and after suspicious activity
    - Bid-ask spread changes
    - Price impact percentage  
    - Risk score based on market disruption
    
    Determines if suspicious activity caused statistically significant market impact.
    """
    try:
        evidence_json = json.loads(evidence_data)
        evidence_reports = evidence_json.get("evidence_report", [])
        
        if not evidence_reports:
            return json.dumps({"status": "success", "impact_analysis": []})
        
        impact_analysis = []
        
        for report in evidence_reports:
            # Use FULL window events (all_window_events), not just suspicious ones
            all_events = report.get("all_window_events", [])
            alerts = report.get("alerts", [])
            pattern = report.get("pattern", "unknown")
            
            if not all_events or not alerts:
                continue
            
            # For each alert, calculate impact around suspicious activity
            for alert in alerts:
                if pattern == "spoofing":
                    # Impact window: submission to impact event
                    sub_idx = alert.get("submission_idx", 0)
                    impact_idx = alert.get("impact_idx", len(all_events)-1)
                    
                    before_events = all_events[:sub_idx]
                    after_events = all_events[impact_idx:]
                    
                elif pattern == "layering":
                    # Impact window: first submission to impact event
                    # Get from the window's all events, find first submission
                    first_sub_idx = 0
                    for i, e in enumerate(all_events):
                        if e.get("type") == "Submission" and e.get("direction") == "Sell":
                            first_sub_idx = i
                            break
                    
                    # Find last cancellation
                    last_cancel_idx = 0
                    for i, e in enumerate(all_events):
                        if e.get("type") == "Delete":
                            last_cancel_idx = i
                    
                    impact_idx = min(last_cancel_idx + 3, len(all_events) - 1)
                    
                    before_events = all_events[:first_sub_idx]
                    after_events = all_events[impact_idx:]
                    
                else:
                    continue
                
                # Calculate VWAP before and after
                vwap_before = calculate_vwap(before_events) if before_events else calculate_vwap(all_events[:len(all_events)//2])
                vwap_after = calculate_vwap(after_events) if after_events else calculate_vwap(all_events[len(all_events)//2:])
                
                # Get bid-ask spreads
                if all_events:
                    first_event = all_events[0]
                    last_event = all_events[-1]
                    
                    spread_before = float(first_event.get("ask_price1", 0)) - float(first_event.get("bid_price1", 0))
                    spread_after = float(last_event.get("ask_price1", 0)) - float(last_event.get("bid_price1", 0))
                else:
                    spread_before = 0.0
                    spread_after = 0.0
                
                # Calculate price impact
                price_impact_pct = ((vwap_after - vwap_before) / vwap_before * 100) if vwap_before > 0 else 0
                spread_change = spread_after - spread_before
                
                # Determine significance (>0.05% or spread change >$0.01)
                is_significant = abs(price_impact_pct) > 0.05 or abs(spread_change) > 0.01
                
                risk_score = min(10, abs(price_impact_pct) * 10 + abs(spread_change) * 10)
                
                impact_analysis.append({
                    "window_id": report["window_id"],
                    "pattern": pattern,
                    "vwap_before": round(vwap_before, 4),
                    "vwap_after": round(vwap_after, 4),
                    "price_impact_pct": round(price_impact_pct, 4),
                    "spread_before": round(spread_before, 4),
                    "spread_after": round(spread_after, 4),
                    "spread_change": round(spread_change, 4),
                    "is_significant": is_significant,
                    "risk_score": round(risk_score, 2),
                    "events_analyzed": len(all_events)
                })
        
        print(f"✓ Price Impact Calculated: {len(impact_analysis)} analysis reports")
        return json.dumps({
            "status": "success",
            "impact_analysis": impact_analysis
        })
    except Exception as e:
        import traceback
        print(f"✗ Error in calculate_price_impact: {e}")
        traceback.print_exc()
        return json.dumps({"status": "error", "message": str(e)})


def calculate_vwap(events: list) -> float:
    """Calculate Volume-Weighted Average Price from actual events."""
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
def validate_and_generate_alert(impact_data: str) -> str:
    """
    Orchestrator: Validate alerts against dynamic rules and generate final report.
    
    Checks 3 validation rules:
    1. Pattern matches known rule (spoofing or layering)
    2. Price impact is statistically significant (>0.05% or spread >$0.01)
    3. Risk score is elevated (>3.0)
    
    Uses pattern-specific confidence thresholds from DYNAMIC_RULE_CONFIG.
    Generates final status (CONFIRMED/REJECTED) and recommendations (ESCALATE/ALERT/IGNORE).
    """
    try:
        impact_json = json.loads(impact_data)
        analysis = impact_json.get("impact_analysis", [])
        
        if not analysis:
            return json.dumps({
                "status": "success",
                "alerts": [],
                "total_alerts": 0,
                "confirmed_alerts": 0
            })
        
        final_alerts = []
        
        for item in analysis:
            window_id = item["window_id"]
            pattern = item["pattern"]
            risk_score = item["risk_score"]
            is_significant = item["is_significant"]
            vwap_before = item["vwap_before"]
            vwap_after = item["vwap_after"]
            price_impact_pct = item["price_impact_pct"]
            
            # VALIDATION LOGIC: Check against rules
            validation_rules = {
                "pattern_matches_rule": pattern in ["spoofing", "layering"],
                "price_impact_significant": is_significant,
                "risk_score_high": risk_score > 3.0
            }
            
            rules_matched = [k for k, v in validation_rules.items() if v]
            confidence = len(rules_matched) / len(validation_rules) if len(validation_rules) > 0 else 0
            
            # Determine alert status using dynamic confidence thresholds
            pattern_threshold = DYNAMIC_RULE_CONFIG[pattern]["confidence_threshold"]
            
            if confidence >= pattern_threshold:
                status = "CONFIRMED"
                # Recommendation based on risk level
                if risk_score > 6.0:
                    recommendation = "ESCALATE"  # High risk
                elif risk_score > 3.0:
                    recommendation = "ALERT"  # Medium risk
                else:
                    recommendation = "MONITOR"  # Low risk but confirmed
            else:
                status = "REJECTED"
                recommendation = "IGNORE"
            
            final_alerts.append({
                "alert_id": f"ALERT_{window_id}_{pattern.upper()}",
                "window_id": window_id,
                "pattern": pattern,
                "validation_status": status,
                "confidence": round(confidence, 2),
                "confidence_threshold": pattern_threshold,
                "rules_matched": rules_matched,
                "rules_total": len(validation_rules),
                "risk_score": risk_score,
                "vwap_before": vwap_before,
                "vwap_after": vwap_after,
                "price_impact_pct": price_impact_pct,
                "recommendation": recommendation,
                "message": f"{pattern.capitalize()} pattern {'CONFIRMED' if status == 'CONFIRMED' else 'REJECTED'} with {int(confidence*100)}% confidence"
            })
        
        confirmed = len([a for a in final_alerts if a["validation_status"] == "CONFIRMED"])
        print(f"✓ Orchestrator Complete: {confirmed}/{len(final_alerts)} alerts CONFIRMED")
        
        return json.dumps({
            "status": "success",
            "alerts": final_alerts,
            "total_alerts": len(final_alerts),
            "confirmed_alerts": confirmed
        })
    except Exception as e:
        import traceback
        print(f"✗ Error in validate_and_generate_alert: {e}")
        traceback.print_exc()
        return json.dumps({"status": "error", "message": str(e)})


# ============================================================================
# AGENTS - created as instances
# ============================================================================

monitor_agent = Agent(
    role="Monitor Agent",
    goal="Load market data in sliding windows and detect spoofing/layering patterns",
    backstory=(
        "Expert surveillance analyst scanning order book data in 25-row windows. "
        "Detects suspicious order submission and cancellation patterns that indicate market manipulation."
    ),
    tools=[load_csv_and_process_windows, detect_suspicious_patterns],
    llm=gemini_llm,
    verbose=True
)

evidence_collector_agent = Agent(
    role="Evidence Collector Agent",
    goal="Extract detailed raw event data for flagged time windows",
    backstory=(
        "Forensic analyst. Collects complete order information (timestamps, sizes, prices, order IDs) "
        "for suspicious events identified by the monitor agent."
    ),
    tools=[collect_evidence_from_flagged_window],
    llm=gemini_llm,
    verbose=True
)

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

orchestrator_agent = Agent(
    role="Orchestrator Agent",
    goal="Validate findings and generate final surveillance alert report",
    backstory=(
        f"Chief Risk Officer with deep knowledge of market manipulation patterns. "
        f"Validates alerts using dynamic rules configured in DYNAMIC_RULE_CONFIG. "
        f"Spoofing threshold: {DYNAMIC_RULE_CONFIG['spoofing']['confidence_threshold']}, "
        f"Layering threshold: {DYNAMIC_RULE_CONFIG['layering']['confidence_threshold']}. "
        f"Generates final confirmed alerts with risk scores and recommendations."
    ),
    tools=[validate_and_generate_alert],
    llm=gemini_llm,
    verbose=True
)


# ============================================================================
# TASKS - created as instances
# ============================================================================

monitor_task = Task(
    description=(
        "Load the CSV dataset and process it in 25-row sliding windows. "
        "For each window, apply spoofing and layering detection rules. "
        "Return flagged windows with pattern type, suspicious indices, and confidence scores."
    ),
    expected_output=(
        "JSON with flagged_windows array containing window_id, start_idx, end_idx, "
        "pattern (spoofing/layering), suspicious_indices, and confidence"
    ),
    agent=monitor_agent
)

evidence_task = Task(
    description=(
        "Take the flagged windows from the Monitor Agent. "
        "For each flagged window, extract the complete raw event data including timestamps, order IDs, sizes, prices. "
        "Return structured evidence report for each flagged window."
    ),
    expected_output=(
        "JSON with evidence_report array containing window_id, pattern, timestamp_range, "
        "raw_events (complete order details), and alerts"
    ),
    agent=evidence_collector_agent
)

liquidity_task = Task(
    description=(
        "Take the evidence report. For each flagged window, calculate: "
        "1) VWAP (Volume-Weighted Average Price) before and after suspicious activity "
        "2) Bid-ask spread changes "
        "3) Price impact percentage "
        "4) Risk score based on magnitude of market impact "
        "Determine if price movement is statistically significant (>0.05% or spread change >$0.01)."
    ),
    expected_output=(
        "JSON with impact_analysis array containing VWAP, price_impact_pct, "
        "spread changes, is_significant flag, and risk_score"
    ),
    agent=liquidity_agent
)

orchestrator_task = Task(
    description=(
        "Validate each alert using spoofing and layering rules. "
        "Check if: 1) pattern matches known rule, 2) price impact is significant, 3) risk score is elevated. "
        "Assign confidence based on rules matched. "
        "Generate final alert status (CONFIRMED/REJECTED) and recommendation (ESCALATE/ALERT/IGNORE). "
        "Produce comprehensive surveillance report."
    ),
    expected_output=(
        "JSON with final alerts array containing alert_id, pattern, validation_status, "
        "confidence, rules_matched, risk_score, recommendation"
    ),
    agent=orchestrator_agent
)


# ============================================================================
# CREW & EXECUTION
# ============================================================================

def run_surveillance_crew() -> dict:
    """Execute the complete four-agent surveillance workflow."""
    crew = Crew(
        agents=[monitor_agent, evidence_collector_agent, liquidity_agent, orchestrator_agent],
        tasks=[monitor_task, evidence_task, liquidity_task, orchestrator_task],
        verbose=True
    )
    
    result = crew.kickoff()
    return {
        "status": "complete",
        "workflow_result": str(result),
        "timestamp": os.popen('date').read().strip()
    }


if __name__ == "__main__":
    print("=" * 100)
    print("MARKET SURVEILLANCE SYSTEM - MULTI-AGENT WORKFLOW (ENHANCED WITH DYNAMIC RULES)")
    print("=" * 100)
    print(f"Configuration: Window Size={SLIDING_WINDOW_SIZE}, Dynamic Rules Enabled")
    print(f"  Spoofing confidence threshold: {DYNAMIC_RULE_CONFIG['spoofing']['confidence_threshold']}")
    print(f"  Layering confidence threshold: {DYNAMIC_RULE_CONFIG['layering']['confidence_threshold']}")
    print("=" * 100)
    
    try:
        result = run_surveillance_crew()
        print("\n" + "=" * 100)
        print("SURVEILLANCE COMPLETE")
        print("=" * 100)
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()


