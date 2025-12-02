import statistics


def detect_spoofing_in_window(window: dict) -> dict:
    events = window.get("events", [])
    alerts = []

    if not events:
        return {
            "window_id": window.get("window_id", 0),
            "pattern": "spoofing",
            "alerts": [],
            "count": 0
        }

    submission_sizes = [float(e.get("size", 0)) for e in events 
                       if e.get("type") == "Submission" and float(e.get("size", 0)) > 0]

    median_size = statistics.median(submission_sizes) if submission_sizes else 0
    best_bid_size = max([float(e.get("bid_size1", 0)) for e in events], default=0)

    size_threshold = max(median_size * 3 if median_size > 0 else 100,
                        best_bid_size * 1.5 if best_bid_size > 0 else 100)

    for i, event in enumerate(events):
        if event.get("type") != "Submission" or event.get("direction") != "Sell":
            continue

        size = float(event.get("size", 0))
        if size < size_threshold:
            continue

        order_id = event.get("order_id")
        submission_price = float(event.get("ask_price1", 0))

        cancel_idx = None
        for j in range(i + 1, min(i + 6, len(events))):
            if events[j].get("order_id") == order_id and events[j].get("type") == "Delete":
                cancel_idx = j
                break

        if cancel_idx is None:
            continue

        impact_idx = None
        max_price = submission_price
        for k in range(cancel_idx + 1, min(cancel_idx + 4, len(events))):
            price = float(events[k].get("ask_price1", 0))
            if price > max_price:
                max_price = price
                if price >= submission_price + 0.01:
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

    return {
        "window_id": window.get("window_id", 0),
        "pattern": "spoofing",
        "alerts": alerts,
        "count": len(alerts)
    }


def detect_layering_in_window(window: dict) -> dict:
    events = window.get("events", [])
    alerts = []

    if not events:
        return {
            "window_id": window.get("window_id", 0),
            "pattern": "layering",
            "alerts": [],
            "count": 0
        }

    submission_sizes = [float(e.get("size", 0)) for e in events 
                       if e.get("type") == "Submission" and float(e.get("size", 0)) > 0]

    median_size = statistics.median(submission_sizes) if submission_sizes else 0
    best_bid_size = max([float(e.get("bid_size1", 0)) for e in events], default=0)

    size_threshold = max(median_size * 3 if median_size > 0 else 100,
                        best_bid_size * 1.5 if best_bid_size > 0 else 100)

    sell_submissions = []
    for i, event in enumerate(events):
        if event.get("type") == "Submission" and event.get("direction") == "Sell":
            sell_submissions.append((i, event))

    if len(sell_submissions) < 3:
        return {
            "window_id": window.get("window_id", 0),
            "pattern": "layering",
            "alerts": [],
            "count": 0
        }

    aggregate_size = sum(float(e[1].get("size", 0)) for e in sell_submissions)

    if aggregate_size < size_threshold:
        return {
            "window_id": window.get("window_id", 0),
            "pattern": "layering",
            "alerts": [],
            "count": 0
        }

    order_ids = set(e[1].get("order_id") for e in sell_submissions)

    cancellations = []
    for i, event in enumerate(events):
        if event.get("type") == "Delete" and event.get("order_id") in order_ids:
            cancellations.append((i, event))

    if len(cancellations) < 3:
        return {
            "window_id": window.get("window_id", 0),
            "pattern": "layering",
            "alerts": [],
            "count": 0
        }

    first_sub_price = float(sell_submissions[0][1].get("ask_price1", 0))
    last_cancel_idx = max(c[0] for c in cancellations)

    max_price = first_sub_price
    impact_idx = None
    for k in range(last_cancel_idx + 1, min(last_cancel_idx + 4, len(events))):
        price = float(events[k].get("ask_price1", 0))
        if price > max_price:
            max_price = price
            if price >= first_sub_price + 0.01:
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

    return {
        "window_id": window.get("window_id", 0),
        "pattern": "layering",
        "alerts": alerts,
        "count": len(alerts)
    }
