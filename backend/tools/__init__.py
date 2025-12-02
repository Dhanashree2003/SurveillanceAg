import json
from crewai.tools import tool
from tools.load_csv import load_csv_to_memory, get_sliding_windows
from tools.detection import detect_spoofing_in_window, detect_layering_in_window
from tools.evidence import collect_evidence_from_flagged_window_raw
from tools.impact import calculate_price_impact_raw, calculate_vwap
from tools.validate import validate_and_generate_alert_raw


@tool
def load_csv_and_process_windows() -> str:
    """Load CSV dataset and create sliding windows for processing."""
    try:
        events = load_csv_to_memory("datasets/sample_dataset.csv")
        windows = get_sliding_windows(events, 25)
        return json.dumps({
            "status": "success",
            "total_events": len(events),
            "total_windows": len(windows),
            "window_size": 25,
            "windows": windows
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@tool
def detect_suspicious_patterns(windows_data: str) -> str:
    """Detect spoofing and layering patterns using dynamic rules."""
    try:
        if isinstance(windows_data, str):
            windows_json = json.loads(windows_data)
        else:
            windows_json = windows_data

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
            spoof_result = detect_spoofing_in_window(window)
            layer_result = detect_layering_in_window(window)

            if spoof_result["count"] > 0:
                suspicious_indices = []
                for a in spoof_result["alerts"]:
                    suspicious_indices.append(a.get("submission_idx"))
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

        return json.dumps({"status": "success", "flagged_windows": flagged_windows, "total_flagged": len(flagged_windows)})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({"status": "error", "message": str(e)})


@tool
def collect_evidence_from_flagged_window(flagged_data: str) -> str:
    """Extract raw event data ONLY for flagged suspicious indices."""
    try:
        result = collect_evidence_from_flagged_window_raw(flagged_data)
        return json.dumps(result)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


@tool
def calculate_price_impact(evidence_data: str) -> str:
    """Calculate price impact using VWAP and spread analysis."""
    try:
        if isinstance(evidence_data, str):
            evidence_json = json.loads(evidence_data)
        else:
            evidence_json = evidence_data
        result = calculate_price_impact_raw(evidence_json)
        return json.dumps(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({"status": "error", "message": str(e)})


@tool
def validate_and_generate_alert(impact_data: str) -> str:
    """Validate alerts against dynamic rules and generate final report."""
    try:
        if isinstance(impact_data, str):
            impact_json = json.loads(impact_data)
        else:
            impact_json = impact_data
        result = validate_and_generate_alert_raw(impact_json)
        return json.dumps(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return json.dumps({"status": "error", "message": str(e)})
