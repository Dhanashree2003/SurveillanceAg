import json
from rules.dynamic_rules import DYNAMIC_RULE_CONFIG


def validate_and_generate_alert_raw(impact_json: dict) -> dict:
    analysis = impact_json.get("impact_analysis", [])
    if not analysis:
        return {"status": "success", "alerts": [], "total_alerts": 0, "confirmed_alerts": 0}

    final_alerts = []
    for item in analysis:
        window_id = item["window_id"]
        pattern = item["pattern"]
        risk_score = item["risk_score"]
        is_significant = item["is_significant"]
        vwap_before = item["vwap_before"]
        vwap_after = item["vwap_after"]
        price_impact_pct = item["price_impact_pct"]

        validation_rules = {
            "pattern_matches_rule": pattern in ["spoofing", "layering"],
            "price_impact_significant": is_significant,
            "risk_score_high": risk_score > 3.0
        }

        rules_matched = [k for k, v in validation_rules.items() if v]
        confidence = len(rules_matched) / len(validation_rules) if len(validation_rules) > 0 else 0

        pattern_threshold = DYNAMIC_RULE_CONFIG.get(pattern, {}).get("confidence_threshold", 0.75)

        if confidence >= pattern_threshold:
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
    return {"status": "success", "alerts": final_alerts, "total_alerts": len(final_alerts), "confirmed_alerts": confirmed}
