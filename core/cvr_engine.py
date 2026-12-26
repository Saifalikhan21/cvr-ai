"""
CVR Engine — Core calculation logic shared by Streamlit app and FastAPI.
Handles all CVR computations: merging cost/value data, calculating margins,
RAG scoring, variance analysis, and portfolio aggregation.
"""

import pandas as pd
import numpy as np
from typing import Optional
from datetime import datetime


# ---------------------------------------------------------------------------
# RAG thresholds
# ---------------------------------------------------------------------------
RAG_GREEN_THRESHOLD = 5.0   # margin % >= 5%
RAG_AMBER_THRESHOLD = 2.0   # margin % >= 2% and < 5%
# Below 2% or negative = RED


def classify_rag(margin_pct: float) -> str:
    """Classify a margin percentage into RAG status."""
    if margin_pct >= RAG_GREEN_THRESHOLD:
        return "GREEN"
    elif margin_pct >= RAG_AMBER_THRESHOLD:
        return "AMBER"
    else:
        return "RED"


def rag_color(rag: str) -> str:
    """Return hex color for RAG status."""
    return {"GREEN": "#22c55e", "AMBER": "#f59e0b", "RED": "#ef4444"}.get(rag, "#6b7280")


# ---------------------------------------------------------------------------
# Industry benchmarks
# ---------------------------------------------------------------------------
INDUSTRY_BENCHMARKS = {
    "Commercial Office": {"min": 3.8, "max": 5.2, "label": "Commercial offices"},
    "Residential": {"min": 4.5, "max": 6.0, "label": "Residential"},
    "Infrastructure / Civils": {"min": 2.5, "max": 4.0, "label": "Infrastructure/civils"},
    "Fit-out / Refurbishment": {"min": 5.0, "max": 8.0, "label": "Fit-out/refurbishment"},
    "Industrial": {"min": 3.0, "max": 5.0, "label": "Industrial"},
}


# ---------------------------------------------------------------------------
# Core CVR generation
# ---------------------------------------------------------------------------
def generate_cvr(cost_df: pd.DataFrame, value_df: pd.DataFrame) -> pd.DataFrame:
    """
    Merge cost and value data and calculate all CVR fields.

    Expected cost columns: Cost Heading, Budget, Cost to Date, Committed Cost, Anticipated Final Cost
    Expected value columns: Cost Heading, Original Contract Value, Approved Variations,
                            Pending Variations, Value to Date, Anticipated Final Value
    """
    # Standardise heading column
    cost_df = cost_df.copy()
    value_df = value_df.copy()

    # Ensure numeric
    numeric_cost_cols = ["Budget", "Cost to Date", "Committed Cost", "Anticipated Final Cost"]
    numeric_value_cols = [
        "Original Contract Value", "Approved Variations", "Pending Variations",
        "Value to Date", "Anticipated Final Value",
    ]

    for col in numeric_cost_cols:
        if col in cost_df.columns:
            cost_df[col] = pd.to_numeric(cost_df[col], errors="coerce").fillna(0)

    for col in numeric_value_cols:
        if col in value_df.columns:
            value_df[col] = pd.to_numeric(value_df[col], errors="coerce").fillna(0)

    # Merge on Cost Heading
    cvr = pd.merge(cost_df, value_df, on="Cost Heading", how="outer").fillna(0)

    # Calculated fields
    cvr["Total Contract Value"] = cvr["Original Contract Value"] + cvr["Approved Variations"]
    cvr["Variance"] = cvr["Budget"] - cvr["Anticipated Final Cost"]
    cvr["Variance %"] = np.where(
        cvr["Budget"] != 0,
        (cvr["Variance"] / cvr["Budget"]) * 100,
        0,
    )
    cvr["Margin"] = cvr["Anticipated Final Value"] - cvr["Anticipated Final Cost"]
    cvr["Margin %"] = np.where(
        cvr["Anticipated Final Value"] != 0,
        (cvr["Margin"] / cvr["Anticipated Final Value"]) * 100,
        0,
    )
    cvr["Cost Completion %"] = np.where(
        cvr["Anticipated Final Cost"] != 0,
        (cvr["Cost to Date"] / cvr["Anticipated Final Cost"]) * 100,
        0,
    )
    cvr["Value Completion %"] = np.where(
        cvr["Anticipated Final Value"] != 0,
        (cvr["Value to Date"] / cvr["Anticipated Final Value"]) * 100,
        0,
    )
    cvr["RAG"] = cvr["Margin %"].apply(classify_rag)
    cvr["Remaining Cost"] = cvr["Anticipated Final Cost"] - cvr["Cost to Date"]
    cvr["Remaining Value"] = cvr["Anticipated Final Value"] - cvr["Value to Date"]

    return cvr


# ---------------------------------------------------------------------------
# Summary metrics
# ---------------------------------------------------------------------------
def calculate_summary(cvr: pd.DataFrame) -> dict:
    """Calculate overall project summary metrics."""
    total_budget = cvr["Budget"].sum()
    total_contract_value = cvr["Total Contract Value"].sum()
    total_original_value = cvr["Original Contract Value"].sum()
    total_approved_variations = cvr["Approved Variations"].sum()
    total_pending_variations = cvr["Pending Variations"].sum()
    total_anticipated_final_value = cvr["Anticipated Final Value"].sum()
    total_anticipated_final_cost = cvr["Anticipated Final Cost"].sum()
    total_cost_to_date = cvr["Cost to Date"].sum()
    total_value_to_date = cvr["Value to Date"].sum()
    total_margin = total_anticipated_final_value - total_anticipated_final_cost
    total_margin_pct = (
        (total_margin / total_anticipated_final_value * 100)
        if total_anticipated_final_value != 0
        else 0
    )
    total_variance = total_budget - total_anticipated_final_cost
    total_variance_pct = (
        (total_variance / total_budget * 100) if total_budget != 0 else 0
    )
    overall_rag = classify_rag(total_margin_pct)

    red_count = (cvr["RAG"] == "RED").sum()
    amber_count = (cvr["RAG"] == "AMBER").sum()
    green_count = (cvr["RAG"] == "GREEN").sum()

    return {
        "total_budget": total_budget,
        "total_contract_value": total_contract_value,
        "total_original_value": total_original_value,
        "total_approved_variations": total_approved_variations,
        "total_pending_variations": total_pending_variations,
        "total_anticipated_final_value": total_anticipated_final_value,
        "total_anticipated_final_cost": total_anticipated_final_cost,
        "total_cost_to_date": total_cost_to_date,
        "total_value_to_date": total_value_to_date,
        "total_margin": total_margin,
        "total_margin_pct": round(total_margin_pct, 2),
        "total_variance": total_variance,
        "total_variance_pct": round(total_variance_pct, 2),
        "overall_rag": overall_rag,
        "red_packages": red_count,
        "amber_packages": amber_count,
        "green_packages": green_count,
        "total_remaining_cost": total_anticipated_final_cost - total_cost_to_date,
        "total_remaining_value": total_anticipated_final_value - total_value_to_date,
    }


# ---------------------------------------------------------------------------
# Movement analysis
# ---------------------------------------------------------------------------
def analyse_movement(
    current_cvr: pd.DataFrame, previous_cvr: pd.DataFrame
) -> pd.DataFrame:
    """Compare two CVR periods and identify movements."""
    current = current_cvr[
        ["Cost Heading", "Anticipated Final Cost", "Anticipated Final Value", "Margin", "Margin %"]
    ].copy()
    previous = previous_cvr[
        ["Cost Heading", "Anticipated Final Cost", "Anticipated Final Value", "Margin", "Margin %"]
    ].copy()

    merged = pd.merge(
        current,
        previous,
        on="Cost Heading",
        suffixes=("_current", "_previous"),
        how="outer",
    ).fillna(0)

    merged["Cost Movement"] = (
        merged["Anticipated Final Cost_current"] - merged["Anticipated Final Cost_previous"]
    )
    merged["Value Movement"] = (
        merged["Anticipated Final Value_current"] - merged["Anticipated Final Value_previous"]
    )
    merged["Margin Movement"] = merged["Margin_current"] - merged["Margin_previous"]
    merged["Margin % Movement"] = merged["Margin %_current"] - merged["Margin %_previous"]
    merged["Significant"] = merged["Margin % Movement"].abs() >= 2.0

    return merged


# ---------------------------------------------------------------------------
# Benchmark comparison
# ---------------------------------------------------------------------------
def compare_benchmarks(cvr: pd.DataFrame, sector: str) -> pd.DataFrame:
    """Compare package margins against industry benchmarks."""
    benchmark = INDUSTRY_BENCHMARKS.get(sector, {"min": 3.0, "max": 5.0})
    bm_mid = (benchmark["min"] + benchmark["max"]) / 2

    result = cvr[["Cost Heading", "Margin %", "RAG"]].copy()
    result["Benchmark Min %"] = benchmark["min"]
    result["Benchmark Max %"] = benchmark["max"]
    result["Benchmark Mid %"] = bm_mid
    result["vs Benchmark"] = result["Margin %"] - bm_mid
    result["Benchmark Status"] = result.apply(
        lambda r: "Above" if r["Margin %"] >= benchmark["max"]
        else ("At" if r["Margin %"] >= benchmark["min"] else "Below"),
        axis=1,
    )
    return result


# ---------------------------------------------------------------------------
# Cash flow forecast
# ---------------------------------------------------------------------------
def generate_cash_flow(
    cvr: pd.DataFrame,
    project_start: str,
    expected_completion: str,
    current_month: str,
) -> pd.DataFrame:
    """
    Generate a simple linear cash flow projection.
    Returns a DataFrame with monthly planned, actual and projected figures.
    """
    start = pd.Timestamp(project_start)
    end = pd.Timestamp(expected_completion)
    current = pd.Timestamp(current_month + "-01") if len(current_month) <= 7 else pd.Timestamp(current_month)

    total_months = max((end.year - start.year) * 12 + end.month - start.month, 1)
    elapsed_months = max((current.year - start.year) * 12 + current.month - start.month, 1)
    remaining_months = max(total_months - elapsed_months, 1)

    total_budget = cvr["Budget"].sum()
    total_afc = cvr["Anticipated Final Cost"].sum()
    total_ctd = cvr["Cost to Date"].sum()
    remaining_cost = total_afc - total_ctd

    # Build monthly profile using an S-curve approximation
    months = pd.date_range(start, end, freq="MS")
    records = []
    cumulative_planned = 0
    cumulative_actual = 0

    for i, month in enumerate(months):
        month_num = i + 1
        # S-curve: use a simple sine-based distribution
        progress = month_num / total_months
        s_weight = np.sin(progress * np.pi) if progress <= 1.0 else 0
        # Normalise later

        records.append({
            "Month": month.strftime("%b %Y"),
            "Month_dt": month,
            "Month_num": month_num,
            "S_weight": s_weight,
        })

    df = pd.DataFrame(records)
    total_weight = df["S_weight"].sum()
    df["Planned Monthly"] = (df["S_weight"] / total_weight) * total_budget
    df["Planned Cumulative"] = df["Planned Monthly"].cumsum()

    # For actual: distribute cost to date linearly up to current month
    actual_months = df[df["Month_dt"] <= current].index
    if len(actual_months) > 0:
        actual_weight_total = df.loc[actual_months, "S_weight"].sum()
        if actual_weight_total > 0:
            df.loc[actual_months, "Actual Monthly"] = (
                df.loc[actual_months, "S_weight"] / actual_weight_total
            ) * total_ctd
        else:
            df.loc[actual_months, "Actual Monthly"] = total_ctd / len(actual_months)
    df["Actual Monthly"] = df["Actual Monthly"].fillna(0)
    df["Actual Cumulative"] = df["Actual Monthly"].cumsum()

    # For projected: remaining cost distributed over remaining months
    future_months = df[df["Month_dt"] > current].index
    if len(future_months) > 0:
        future_weight_total = df.loc[future_months, "S_weight"].sum()
        if future_weight_total > 0:
            df.loc[future_months, "Projected Monthly"] = (
                df.loc[future_months, "S_weight"] / future_weight_total
            ) * remaining_cost
        else:
            df.loc[future_months, "Projected Monthly"] = remaining_cost / len(future_months)

    df["Projected Monthly"] = df["Projected Monthly"].fillna(0)
    # Projected cumulative starts from actual
    df["Projected Cumulative"] = df["Actual Cumulative"]
    for idx in future_months:
        prev = df.loc[idx - 1, "Projected Cumulative"] if idx > 0 else total_ctd
        df.loc[idx, "Projected Cumulative"] = prev + df.loc[idx, "Projected Monthly"]

    # Peak cash demand
    df["Cash Requirement"] = df[["Planned Monthly", "Projected Monthly"]].max(axis=1)

    return df[
        ["Month", "Month_dt", "Month_num", "Planned Monthly", "Planned Cumulative",
         "Actual Monthly", "Actual Cumulative", "Projected Monthly", "Projected Cumulative",
         "Cash Requirement"]
    ]


# ---------------------------------------------------------------------------
# Portfolio aggregation
# ---------------------------------------------------------------------------
def aggregate_portfolio(projects: list[dict]) -> dict:
    """
    Aggregate multiple project summaries into a portfolio view.
    Each item in `projects` should be a dict with keys:
      project_name, summary (from calculate_summary), cvr (DataFrame)
    """
    total_value = sum(p["summary"]["total_anticipated_final_value"] for p in projects)
    total_cost = sum(p["summary"]["total_anticipated_final_cost"] for p in projects)
    total_margin = total_value - total_cost
    blended_margin_pct = (total_margin / total_value * 100) if total_value else 0

    rag_counts = {"GREEN": 0, "AMBER": 0, "RED": 0}
    for p in projects:
        rag_counts[p["summary"]["overall_rag"]] += 1

    total_risk = sum(
        abs(p["summary"]["total_variance"])
        for p in projects
        if p["summary"]["total_variance"] < 0
    )

    ranked = sorted(projects, key=lambda p: p["summary"]["total_margin_pct"])

    return {
        "total_projects": len(projects),
        "total_portfolio_value": total_value,
        "total_portfolio_cost": total_cost,
        "total_portfolio_margin": total_margin,
        "blended_margin_pct": round(blended_margin_pct, 2),
        "rag_counts": rag_counts,
        "total_risk_exposure": total_risk,
        "projects_ranked": ranked,
    }


# ---------------------------------------------------------------------------
# Trend analysis
# ---------------------------------------------------------------------------
def analyse_trends(historical_data: list[dict]) -> pd.DataFrame:
    """
    Analyse trends across multiple months.
    historical_data: list of dicts with keys: month, cvr (DataFrame), summary (dict)
    Returns a DataFrame with monthly overall metrics.
    """
    records = []
    for entry in historical_data:
        s = entry["summary"]
        records.append({
            "Month": entry["month"],
            "Total Margin %": s["total_margin_pct"],
            "Total Margin": s["total_margin"],
            "Total Cost": s["total_anticipated_final_cost"],
            "Total Value": s["total_anticipated_final_value"],
            "RED Packages": s["red_packages"],
            "AMBER Packages": s["amber_packages"],
        })
    return pd.DataFrame(records)


def analyse_package_trends(historical_data: list[dict]) -> pd.DataFrame:
    """
    Analyse per-package trends across months.
    Returns a long-form DataFrame suitable for plotting.
    """
    records = []
    for entry in historical_data:
        for _, row in entry["cvr"].iterrows():
            records.append({
                "Month": entry["month"],
                "Cost Heading": row["Cost Heading"],
                "Margin %": row["Margin %"],
                "Anticipated Final Cost": row["Anticipated Final Cost"],
                "Anticipated Final Value": row["Anticipated Final Value"],
                "RAG": row["RAG"],
            })
    return pd.DataFrame(records)


def detect_deterioration(pkg_trends: pd.DataFrame) -> list[dict]:
    """
    Detect packages with 2+ consecutive months of margin deterioration.
    Returns a list of warning dicts.
    """
    warnings = []
    for heading in pkg_trends["Cost Heading"].unique():
        pkg = pkg_trends[pkg_trends["Cost Heading"] == heading].sort_values("Month")
        if len(pkg) < 2:
            continue
        margins = pkg["Margin %"].values
        consecutive_drops = 0
        for i in range(1, len(margins)):
            if margins[i] < margins[i - 1]:
                consecutive_drops += 1
            else:
                consecutive_drops = 0

        if consecutive_drops >= 2:
            warnings.append({
                "package": heading,
                "consecutive_months": consecutive_drops,
                "current_margin": round(margins[-1], 2),
                "trend": "deteriorating",
            })
        elif consecutive_drops == 0 and len(margins) >= 3:
            recent = margins[-3:]
            if all(abs(recent[i] - recent[i - 1]) < 0.5 for i in range(1, len(recent))):
                # Check if it was previously deteriorating
                if any(margins[i] < margins[i - 1] for i in range(1, len(margins) - 2)):
                    warnings.append({
                        "package": heading,
                        "consecutive_months": 0,
                        "current_margin": round(margins[-1], 2),
                        "trend": "stabilised",
                    })

    return warnings
