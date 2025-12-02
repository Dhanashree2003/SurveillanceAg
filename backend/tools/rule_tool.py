from crewai.tools import tool

@tool("Rule Matching Tool")
def apply_rules(events: list):
    """
    Apply spoofing and layering rules to dataset.
    Returns flagged windows in JSON format.
    """
    alerts = []

    # Spoofing rule
    for i, e in enumerate(events):
        if e["type"] == "Submission" and e["direction"] == "Sell":
            if e["size"] >= 300 or e["size"] >= 5 * e["bid_size1"]:
                for j in range(i+1, min(i+6, len(events))):
                    if events[j]["order_id"] == e["order_id"] and events[j]["type"] == "Delete":
                        for k in range(j+1, min(j+6, len(events))):
                            if events[k]["ask_price1"] > e["ask_price1"] + 0.03:
                                alerts.append({
                                    "pattern": "spoofing",
                                    "submission": e,
                                    "cancel": events[j],
                                    "impact": events[k]
                                })
                                break

    # Layering rule
    subs = [ev for ev in events if ev["type"]=="Submission" and ev["direction"]=="Sell"]
    if len(subs) >= 3:
        agg = sum(ev["size"] for ev in subs)
        if agg >= 300:
            cancels = [ev for ev in events if ev["type"]=="Delete" and ev["order_id"] in [s["order_id"] for s in subs]]
            if len(cancels) >= 3:
                for ev in events:
                    if ev["ask_price1"] >= subs[0]["ask_price1"] + 0.03:
                        alerts.append({
                            "pattern": "layering",
                            "submissions": subs,
                            "cancels": cancels,
                            "impact": ev
                        })
                        break

    return alerts
