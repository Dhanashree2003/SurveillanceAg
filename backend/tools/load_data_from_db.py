"""
Data Loading Tool for Monitor Agent
====================================

Agent uses this tool to load orderbook windows from MySQL database.
"""

import json
from crewai.tools import tool
from db_config import get_orderbook_window, get_total_orderbook_rows


@tool
def load_orderbook_window(window_index: int = 0):
    """
    Load a 25-row window from the orderbook database.
    
    Args:
        window_index: Which window to load (0 = first 25 rows, 1 = rows 25-50, etc.)
    
    Returns:
        JSON string with window data and metadata
    """
    window_size = 25
    start_index = window_index * window_size
    
    # Load window from database
    window_data = get_orderbook_window(start_index=start_index, window_size=window_size)
    
    if not window_data:
        return json.dumps({
            "status": "error",
            "message": f"Could not load window {window_index}. No data available.",
            "window_index": window_index,
            "rows_loaded": 0
        })
    
    return json.dumps({
        "status": "success",
        "window_index": window_index,
        "rows_loaded": len(window_data),
        "window_data": window_data
    })


@tool
def get_orderbook_stats():
    """
    Get statistics about the orderbook database.
    
    Returns:
        JSON string with total rows and window count
    """
    total_rows = get_total_orderbook_rows()
    window_count = (total_rows + 24) // 25  # Round up
    
    return json.dumps({
        "total_rows": total_rows,
        "window_size": 25,
        "total_windows": window_count,
        "message": f"Database has {total_rows} total rows ({window_count} windows of 25 rows each)"
    })
