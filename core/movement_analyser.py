"""
Movement Analyser — Compares current and previous CVR periods.
Identifies significant movements and generates movement summaries.
"""

import pandas as pd
from core.cvr_engine import analyse_movement, calculate_summary


def get_movement_summary(
    current_cvr: pd.DataFrame,
    previous_cvr: pd.DataFrame,
) -> dict:
    """
    Generate a comprehensive movement summary comparing two periods.
    Returns a dict with movement data and narrative elements.
    """
    movement_df = analyse_movement(current_cvr, previous_cvr)
    current_summary = calculate_summary(current_cvr)
    previous_summary = calculate_summary(previous_cvr)

    # Overall movement
    margin_movement = current_summary["total_margin"] - previous_summary["total_margin"]
    margin_pct_movement = current_summary["total_margin_pct"] - previous_summary["total_margin_pct"]

    # Significant movers (margin moved >2% in either direction)
    significant = movement_df[movement_df["Significant"]].copy()
    cost_increases = movement_df[movement_df["Cost Movement"] > 0].sort_values(
        "Cost Movement", ascending=False
    )
    cost_decreases = movement_df[movement_df["Cost Movement"] < 0].sort_values(
        "Cost Movement"
    )
    value_increases = movement_df[movement_df["Value Movement"] > 0].sort_values(
        "Value Movement", ascending=False
    )

    # Top movers
    top_cost_increases = []
    for _, row in cost_increases.head(3).iterrows():
        top_cost_increases.append({
            "package": row["Cost Heading"],
            "movement": row["Cost Movement"],
            "current_cost": row["Anticipated Final Cost_current"],
            "previous_cost": row["Anticipated Final Cost_previous"],
        })

    top_value_increases = []
    for _, row in value_increases.head(3).iterrows():
        top_value_increases.append({
            "package": row["Cost Heading"],
            "movement": row["Value Movement"],
            "current_value": row["Anticipated Final Value_current"],
            "previous_value": row["Anticipated Final Value_previous"],
        })

    significant_movers = []
    for _, row in significant.iterrows():
        significant_movers.append({
            "package": row["Cost Heading"],
            "margin_movement_pct": round(row["Margin % Movement"], 2),
            "margin_movement_abs": row["Margin Movement"],
            "cost_movement": row["Cost Movement"],
            "value_movement": row["Value Movement"],
            "direction": "improved" if row["Margin % Movement"] > 0 else "deteriorated",
        })

    return {
        "movement_df": movement_df,
        "margin_movement": margin_movement,
        "margin_pct_movement": round(margin_pct_movement, 2),
        "current_margin_pct": current_summary["total_margin_pct"],
        "previous_margin_pct": previous_summary["total_margin_pct"],
        "top_cost_increases": top_cost_increases,
        "top_value_increases": top_value_increases,
        "significant_movers": significant_movers,
        "packages_improved": len([m for m in significant_movers if m["direction"] == "improved"]),
        "packages_deteriorated": len([m for m in significant_movers if m["direction"] == "deteriorated"]),
    }
