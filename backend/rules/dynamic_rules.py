DYNAMIC_RULE_CONFIG = {
    "spoofing": {
        "median_multiplier": 5,
        "top_of_book_multiplier": 2,
        "cancellation_latency_window": 5,
        "price_move_tick_multiplier": 3,
        "spread_percentage": 0.6,
        "confidence_threshold": 0.75
    },
    "layering": {
        "submission_count_min": 3,
        "aggregate_size_median_multiplier": 5,
        "top_of_book_percentage": 1.5,
        "cancellation_count_min": 3,
        "time_window_seconds": 10,
        "price_move_tick_multiplier": 2,
        "spread_percentage": 0.4,
        "confidence_threshold": 0.70
    }
}
