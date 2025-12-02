"""
HOW THE SLIDING WINDOW WORKFLOW SCALES TO 100 DATASETS

Example: You have 100 market datasets, each with different dates/symbols
Each dataset: 1,000 - 100,000+ order events
Goal: Apply spoofing/layering detection to every chunk


ARCHITECTURE OVERVIEW
=====================

┌─────────────────────────────────────────────────────────────────────┐
│ INPUT: 100 Datasets (CSV files or DB tables)                        │
│ Each: Apple_2025-01-20.csv, Apple_2025-01-21.csv, ..., SPY_2025.csv│
└─────────────────────────────────────────────────────────────────────┘
                                ↓
┌─────────────────────────────────────────────────────────────────────┐
│ SLIDING WINDOW PROCESSING (Size = 25 rows)                          │
│                                                                     │
│ For each dataset:                                                   │
│   Dataset = 1000 rows                                               │
│   Windows = [rows 0-25, rows 25-50, rows 50-75, ..., rows 975-1000]│
│   Total Windows per Dataset = 1000 / 25 = 40 windows                │
│                                                                     │
│ For 100 datasets:                                                   │
│   Total Windows = 100 × 40 = 4,000 windows to process              │
└─────────────────────────────────────────────────────────────────────┘
                                ↓
┌─────────────────────────────────────────────────────────────────────┐
│ MONITOR AGENT: Process all 4,000 windows                            │
│                                                                     │
│ For each window:                                                    │
│   1. Check: Does it contain spoofing pattern?                       │
│      - Large order (≥300 or ≥5x bid size)?                          │
│      - Cancelled within 5 events?                                   │
│      - Price moved >$0.03 after cancel?                             │
│      → Flag if ALL 3 conditions met                                 │
│                                                                     │
│   2. Check: Does it contain layering pattern?                       │
│      - 3+ sell submissions?                                         │
│      - Aggregate size ≥300?                                         │
│      - 3+ cancellations?                                            │
│      - Price moved >$0.03?                                          │
│      → Flag if ALL 4 conditions met                                 │
│                                                                     │
│ OUTPUT: ~20-50 flagged windows (2-5% detection rate typical)        │
└─────────────────────────────────────────────────────────────────────┘
                                ↓
┌─────────────────────────────────────────────────────────────────────┐
│ EVIDENCE COLLECTOR AGENT: Extract details from flagged windows      │
│                                                                     │
│ For each of ~40 flagged windows:                                    │
│   1. Get the window slice (25 rows)                                 │
│   2. Extract suspicious orders (order IDs, timestamps, sizes, prices)
│   3. Return full event details for manual review                    │
│                                                                     │
│ OUTPUT: Evidence reports for ~40 windows                            │
└─────────────────────────────────────────────────────────────────────┘
                                ↓
┌─────────────────────────────────────────────────────────────────────┐
│ LIQUIDITY AGENT: Calculate price impact                             │
│                                                                     │
│ For each of ~40 flagged windows:                                    │
│   1. Calculate VWAP before suspicious activity                      │
│   2. Calculate VWAP after suspicious activity                       │
│   3. Compare bid-ask spreads                                        │
│   4. Compute price_impact_pct = |VWAP_after - VWAP_before| / VWAP  │
│   5. Determine: Is impact significant (>0.05% or spread >$0.01)?    │
│   6. Calculate risk_score (0-10)                                    │
│                                                                     │
│ OUTPUT: Impact metrics for ~40 windows                              │
└─────────────────────────────────────────────────────────────────────┘
                                ↓
┌─────────────────────────────────────────────────────────────────────┐
│ ORCHESTRATOR AGENT: Validate & Generate Alerts                      │
│                                                                     │
│ For each of ~40 flagged windows:                                    │
│   1. Check: Does it match known patterns? (YES)                     │
│   2. Check: Is price impact significant? (YES/NO)                   │
│   3. Check: Is risk_score > 3.0? (YES/NO)                           │
│   4. confidence = (rules_matched / total_rules)                     │
│   5. If confidence ≥ threshold → CONFIRMED                          │
│      Else → REJECTED                                                │
│   6. Assign recommendation: ESCALATE / ALERT / IGNORE               │
│                                                                     │
│ OUTPUT: Final alerts (typically 30-35 confirmed out of 40)          │
└─────────────────────────────────────────────────────────────────────┘


NUMERICAL EXAMPLE WITH YOUR DATA
==================================

Your sample dataset: 21 rows of order events

Step 1: Create Windows
   Window 0: rows 0-25 (all 21 rows + padding)
   Total windows: 1

Step 2: Monitor Agent Detects
   Window 0 Analysis:
   - Check spoofing: Order 2001 large submission → Cancel → Price up → ✓ DETECTED
   - Check layering: Orders 3001, 3002, 3003 layered → Cancel all → Price up → ✓ DETECTED
   Flagged: 2 alerts (1 spoofing + 1 layering)

Step 3: Evidence Collector Extracts
   Alert 1 (Spoofing):
   - Order 2001: submitted at idx 0, cancelled at idx 5, impact at idx 6
   - Raw events: [order details...]
   
   Alert 2 (Layering):
   - Orders 3001-3003: submitted at idx 14-16, cancelled at idx 17-19, impact at idx 20
   - Raw events: [order details...]

Step 4: Liquidity Agent Calculates
   Alert 1 (Spoofing):
   - VWAP before: $223.89
   - VWAP after: $224.02
   - Price impact: +0.058%
   - Spread change: +$0.05
   - is_significant: TRUE (spread widened)
   - risk_score: 5.8
   
   Alert 2 (Layering):
   - VWAP before: $223.96
   - VWAP after: $224.00
   - Price impact: +0.018%
   - Spread change: +$0.25
   - is_significant: TRUE
   - risk_score: 2.5

Step 5: Orchestrator Validates
   Alert 1 (Spoofing):
   - pattern_matches_rule: TRUE ✓
   - price_impact_significant: TRUE ✓
   - risk_score_high (>3.0): TRUE ✓
   - confidence: 3/3 = 1.0 (100%)
   - status: CONFIRMED
   - recommendation: ESCALATE (risk_score 5.8 > 6.0? No) → ALERT
   
   Alert 2 (Layering):
   - pattern_matches_rule: TRUE ✓
   - price_impact_significant: TRUE ✓
   - risk_score_high (>3.0): FALSE ✗
   - confidence: 2/3 = 0.67 (67%)
   - status: REJECTED (67% < 70% threshold)
   - recommendation: IGNORE


SCALING TO 100 DATASETS (PSEUDO-CODE)
======================================

def process_all_datasets(dataset_list):
    all_alerts = []
    
    for dataset_path in dataset_list:  # 100 times
        print(f"Processing {dataset_path}...")
        
        # Load & window
        events = load_csv_to_memory(dataset_path)
        windows = get_sliding_windows(events, window_size=25)
        
        # Detect patterns
        for window in windows:
            spoof_alerts = detect_spoofing_in_window(window)
            layer_alerts = detect_layering_in_window(window)
            
            if spoof_alerts or layer_alerts:
                all_alerts.append({
                    "dataset": dataset_path,
                    "window_id": window["window_id"],
                    "spoofing": spoof_alerts,
                    "layering": layer_alerts
                })
    
    return all_alerts


OPTIMIZATION STRATEGIES FOR 100 DATASETS
==========================================

1. PARALLEL PROCESSING
   - Process 4 datasets in parallel (using multiprocessing)
   - Each process handles its own windows
   - Reduces total time by 4x

2. INCREMENTAL LOADING
   Instead of: load all → window → detect
   Do this:   load chunk 1 → window → detect
              load chunk 2 → window → detect
              (saves memory)

3. DATABASE QUERYING
   Instead of: read CSV files
   Do this:   SELECT * FROM orders WHERE symbol='AAPL' AND date='2025-01-20'
                  ORDER BY timestamp LIMIT 25 OFFSET 0
              → Windows are SQL queries, not in-memory arrays

4. CACHE RULES
   - Load SPOOFING_RULES and LAYERING_RULES once
   - Reuse for all 4,000 windows (not recomputing every window)

5. EARLY TERMINATION
   - If a window has no submissions/deletions, skip pattern detection
   - Saves computation for low-activity periods


CURRENT CODE FLOW (1 Dataset, 1 Window Size=25)
================================================

CSV (21 rows)
    ↓
load_csv_to_memory()  → [21 event dicts]
    ↓
get_sliding_windows(25)  → [1 window with 21 events]
    ↓
detect_suspicious_patterns()
    ├→ detect_spoofing_in_window()  → 1 spoofing alert
    ├→ detect_layering_in_window()  → 1 layering alert
    ↓
collect_evidence_from_flagged_window()  → Raw event details
    ↓
calculate_price_impact()  → VWAP, spread, risk_score
    ↓
validate_and_generate_alert()  → CONFIRMED/REJECTED with confidence


MODIFIED FLOW FOR 100 DATASETS (Pseudo)
=========================================

For dataset_i in [1...100]:
    CSV_i (1000-100k rows)
        ↓
    load_csv_to_memory(CSV_i)  → [1000-100k event dicts]
        ↓
    windows_i = get_sliding_windows(25)  → [40-4000 windows]
        ↓
    For window_j in windows_i:
        detect_suspicious_patterns(window_j)  → flagged or not
        
        if flagged:
            collect_evidence_from_flagged_window(window_j)
            calculate_price_impact(window_j)
            validate_and_generate_alert(window_j)  → Alert report
    
    store_alerts(dataset_i, alerts_i)

Return: consolidated alerts from all 100 datasets


TO IMPLEMENT 100-DATASET PROCESSING
====================================

Option 1: Loop over CSV files (your current approach)

def process_all_csv_files(data_dir):
    csv_files = glob.glob(f"{data_dir}/*.csv")  # 100 CSV files
    
    for csv_file in csv_files:
        print(f"Processing {csv_file}...")
        events = load_csv_to_memory(csv_file)
        windows = get_sliding_windows(events)
        
        flagged = detect_suspicious_patterns(windows)
        # Process flagged windows...


Option 2: Query database in chunks (more scalable)

def process_all_db_data(db_connection):
    symbols = ["AAPL", "MSFT", "SPY", ...]  # 100 symbols
    dates = ["2025-01-01", "2025-01-02", ...]  # 365 dates (100 combinations)
    
    for symbol, date in combinations:
        print(f"Processing {symbol} on {date}...")
        
        # Query DB in 25-row chunks
        offset = 0
        while True:
            events = db_connection.query(
                f"SELECT * FROM orders WHERE symbol='{symbol}' AND date='{date}' 
                 ORDER BY timestamp LIMIT 25 OFFSET {offset}"
            )
            
            if not events:
                break
            
            window = {"events": events, "window_id": offset//25, ...}
            flagged = detect_suspicious_patterns([window])
            # Process flagged windows...
            
            offset += 25


EXPECTED RESULTS FOR 100 DATASETS (1000 events each)
=====================================================

Total Events: 100 × 1000 = 100,000
Total Windows: 100 × (1000/25) = 4,000
Expected Spoofing Alerts: 4,000 × 2-5% = 80-200
Expected Layering Alerts: 4,000 × 1-3% = 40-120
Total Flagged Windows: 120-320

After validation (Orchestrator):
Confirmed Spoofing: 60-160 (75% confidence threshold)
Confirmed Layering: 28-84 (70% confidence threshold)
Total Confirmed Alerts: 88-244

Processing Time (single-threaded): ~30-60 seconds
Processing Time (4-thread parallel): ~8-15 seconds


KEY TAKEAWAY
=============

Your sliding window approach scales beautifully:
- Each dataset is independent
- Each window is processed identically
- Can process sequentially OR in parallel
- Same rules apply to all 4,000 windows
- Memory-efficient (only 25 rows in memory per window)

Total workflow: Load → Window → Detect → Extract → Calculate → Validate → Alert

All 4 agents work on the same repeating pattern, just with different data slices.
"""
