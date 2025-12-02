import os
import json
import statistics


def load_csv_to_memory(csv_path: str = "datasets/sample_dataset.csv") -> list:
    """Load CSV and cache in memory for agent access. Strips inline comments before parsing."""
    try:
        if not os.path.isabs(csv_path):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            csv_path = os.path.join(script_dir, '..', csv_path)
            csv_path = os.path.normpath(csv_path)

        # Read raw file and strip inline comments BEFORE pandas parsing
        with open(csv_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # Remove inline comments (text after <--)
        cleaned_lines = []
        for line in lines:
            if '<--' in line:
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



def get_sliding_windows(events: list, window_size: int = 25):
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
