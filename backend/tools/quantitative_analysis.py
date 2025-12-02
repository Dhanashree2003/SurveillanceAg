"""
Quantitative Analysis Tools
============================

Tools for calculating VWAP, bid-ask spread, and price impact.
Used by Liquidity Analysis Agent Task 1.
"""

import json
from crewai.tools import tool


@tool
def calculate_vwap_tool(orders_before: list, orders_after: list) -> str:
    """
    Calculate Volume-Weighted Average Price (VWAP) before and after flagged order.
    
    Args:
        orders_before: List of orders before flagged activity
        orders_after: List of orders after flagged activity
    
    Returns:
        JSON string with VWAP metrics
    """
    def compute_vwap(orders):
        if not orders:
            return 0
        total_volume = sum(o.get('size', 0) for o in orders)
        if total_volume == 0:
            return 0
        weighted_sum = sum(o.get('price', 0) * o.get('size', 0) for o in orders)
        return weighted_sum / total_volume
    
    vwap_before = compute_vwap(orders_before)
    vwap_after = compute_vwap(orders_after)
    vwap_change = vwap_after - vwap_before
    vwap_change_bps = (vwap_change / vwap_before * 10000) if vwap_before != 0 else 0
    
    return json.dumps({
        "status": "success",
        "vwap_before": round(vwap_before, 4),
        "vwap_after": round(vwap_after, 4),
        "vwap_change": round(vwap_change, 4),
        "vwap_change_bps": round(vwap_change_bps, 2)
    })


@tool
def calculate_spread_tool(orders_before: list, orders_after: list) -> str:
    """
    Calculate bid-ask spread before and after flagged order.
    
    Args:
        orders_before: Orders before flagged activity
        orders_after: Orders after flagged activity
    
    Returns:
        JSON string with spread metrics
    """
    def compute_spread(orders):
        if not orders:
            return 0, 0
        buy_orders = [o for o in orders if o.get('direction') == 'Buy']
        sell_orders = [o for o in orders if o.get('direction') == 'Sell']
        
        best_bid = max([o.get('price', 0) for o in buy_orders]) if buy_orders else 0
        best_ask = min([o.get('price', 0) for o in sell_orders]) if sell_orders else 0
        
        spread = best_ask - best_bid if best_bid > 0 and best_ask > 0 else 0
        return spread, best_bid, best_ask
    
    spread_before, bid_before, ask_before = compute_spread(orders_before)
    spread_after, bid_after, ask_after = compute_spread(orders_after)
    
    spread_before_bps = (spread_before / bid_before * 10000) if bid_before > 0 else 0
    spread_after_bps = (spread_after / bid_after * 10000) if bid_after > 0 else 0
    spread_change_pct = ((spread_after - spread_before) / spread_before * 100) if spread_before > 0 else 0
    
    return json.dumps({
        "status": "success",
        "bid_ask_spread_before": round(spread_before, 4),
        "bid_ask_spread_after": round(spread_after, 4),
        "bid_ask_spread_before_bps": round(spread_before_bps, 2),
        "bid_ask_spread_after_bps": round(spread_after_bps, 2),
        "spread_change_percent": round(spread_change_pct, 2),
        "best_bid_before": round(bid_before, 4),
        "best_ask_before": round(ask_before, 4),
        "best_bid_after": round(bid_after, 4),
        "best_ask_after": round(ask_after, 4)
    })


@tool
def calculate_price_impact_tool(price_before: float, price_after: float, volume: float) -> str:
    """
    Calculate price impact and movement statistics.
    
    Args:
        price_before: Price before flagged activity
        price_after: Price after flagged activity
        volume: Volume of flagged order
    
    Returns:
        JSON string with price impact metrics
    """
    if price_before == 0:
        return json.dumps({"status": "error", "message": "Invalid price_before"})
    
    price_change = price_after - price_before
    price_change_pct = (price_change / price_before) * 100
    price_change_bps = (price_change / price_before) * 10000
    
    # Simple impact score: higher volume and price change = higher impact
    impact_score = abs(price_change_bps) * (1 + volume / 1000)
    
    # Statistical significance (simplified)
    is_significant = abs(price_change_bps) > 5  # > 5 bps is significant
    
    return json.dumps({
        "status": "success",
        "price_before": round(price_before, 4),
        "price_after": round(price_after, 4),
        "price_change": round(price_change, 4),
        "price_change_percent": round(price_change_pct, 4),
        "price_change_bps": round(price_change_bps, 2),
        "order_volume": volume,
        "impact_score": round(impact_score, 2),
        "is_statistically_significant": is_significant
    })
