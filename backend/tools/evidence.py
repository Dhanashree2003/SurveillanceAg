import json
from tools.load_csv import load_csv_to_memory


def collect_evidence_from_flagged_window_raw(flagged_json) -> dict:
    """Return structured evidence (dict) for in-process calls.
    This function does not use the @tool decorator — the tool wrapper is defined in tools/__init__.py
    """
    # Accept both dict and string
    if isinstance(flagged_json, str):
        flagged_json = json.loads(flagged_json)

    if isinstance(flagged_json, dict) and "window_id" in flagged_json:
        windows = [flagged_json]
    else:
        windows = flagged_json.get("flagged_windows", [])

    if not windows:
        return {"status": "success", "evidence_report": [], "total_flagged_windows": 0}

    all_events = load_csv_to_memory("datasets/sample_dataset.csv")
    evidence_report = []

    for window in windows:
        start_idx = window.get("start_idx", 0)
        end_idx = window.get("end_idx", 0)
        pattern = window.get("pattern", "unknown")
        suspicious_indices = window.get("suspicious_indices", [])
        alerts = window.get("alerts", [])

        window_events = all_events[start_idx:end_idx] if start_idx < len(all_events) else []
        if not window_events:
            continue

        suspicious_events = []
        for idx in suspicious_indices:
            if idx < len(window_events):
                suspicious_events.append(window_events[idx])

        evidence_report.append({
            "window_id": window.get("window_id", 0),
            "pattern": pattern,
            "timestamp_range": f"Event {start_idx} to {end_idx}",
            "total_events_in_window": len(window_events),
            "flagged_count": len(suspicious_events),
            "flagged_events": suspicious_events,
            "all_window_events": window_events,
            "alerts": alerts
        })

    return {"status": "success", "evidence_report": evidence_report, "total_flagged_windows": len(evidence_report)}
