import json
from tools.detection import *


def calculate_vwap(events: list) -> float:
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


def calculate_price_impact_raw(evidence_json: dict) -> dict:
    evidence_reports = evidence_json.get("evidence_report", [])
    if not evidence_reports:
        return {"status": "success", "impact_analysis": []}

    impact_analysis = []

    for report in evidence_reports:
        all_events = report.get("all_window_events", [])
        flagged_events = report.get("flagged_events", [])
        alerts = report.get("alerts", [])
        pattern = report.get("pattern", "unknown")

        if not all_events or not alerts:
            continue

        for alert in alerts:
            if pattern == "spoofing":
                sub_idx = alert.get("submission_idx", 0)
                impact_idx = alert.get("impact_idx", len(all_events)-1)
                before_events = all_events[:sub_idx]
                after_events = all_events[impact_idx:]
            elif pattern == "layering":
                first_sub_idx = 0
                for i, e in enumerate(all_events):
                    if e.get("type") == "Submission" and e.get("direction") == "Sell":
                        first_sub_idx = i
                        break
                last_cancel_idx = 0
                for i, e in enumerate(all_events):
                    if e.get("type") == "Delete":
                        last_cancel_idx = i
                impact_idx = min(last_cancel_idx + 3, len(all_events) - 1)
                before_events = all_events[:first_sub_idx]
                after_events = all_events[impact_idx:]
            else:
                continue

            vwap_before = calculate_vwap(before_events) if before_events else calculate_vwap(all_events[:len(all_events)//2])
            vwap_after = calculate_vwap(after_events) if after_events else calculate_vwap(all_events[len(all_events)//2:])

            if all_events:
                first_event = all_events[0]
                last_event = all_events[-1]
                spread_before = float(first_event.get("ask_price1", 0)) - float(first_event.get("bid_price1", 0))
                spread_after = float(last_event.get("ask_price1", 0)) - float(last_event.get("bid_price1", 0))
            else:
                spread_before = 0.0
                spread_after = 0.0

            price_impact_pct = ((vwap_after - vwap_before) / vwap_before * 100) if vwap_before > 0 else 0
            spread_change = spread_after - spread_before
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
                "events_analyzed": len(all_events),
                "flagged_event_count": len(flagged_events)
            })

    return {"status": "success", "impact_analysis": impact_analysis}
