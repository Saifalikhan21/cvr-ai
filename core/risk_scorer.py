"""
Risk Scorer — Identifies and scores risks from CVR data.
Generates risk register entries with suggested mitigating actions.
"""

import pandas as pd
from core.cvr_engine import classify_rag


def identify_risks(cvr: pd.DataFrame, summary: dict, movement_data: dict = None) -> list[dict]:
    """
    Identify risks from CVR data.
    Returns a list of risk dicts with package, exposure, likelihood and suggested actions.
    """
    risks = []

    for _, row in cvr.iterrows():
        heading = row["Cost Heading"]
        rag = row["RAG"]
        margin_pct = row["Margin %"]
        variance = row["Variance"]
        variance_pct = row.get("Variance %", 0)
        pending = row.get("Pending Variations", 0)
        anticipated_cost = row["Anticipated Final Cost"]
        budget = row["Budget"]

        # RED packages — high risk
        if rag == "RED":
            exposure = abs(variance) if variance < 0 else abs(row["Margin"])
            actions = _suggest_actions(heading, margin_pct, variance, pending, budget, anticipated_cost)
            risks.append({
                "risk": f"{heading} — Negative or critically low margin ({margin_pct:.1f}%)",
                "package": heading,
                "exposure": exposure,
                "likelihood": "High" if margin_pct < 0 else "Medium",
                "severity": "High",
                "rag": "RED",
                "actions": actions,
            })

        # AMBER packages — medium risk
        elif rag == "AMBER":
            exposure = abs(row["Margin"]) if margin_pct < 3 else abs(variance)
            actions = _suggest_actions(heading, margin_pct, variance, pending, budget, anticipated_cost)
            risks.append({
                "risk": f"{heading} — Margin under pressure ({margin_pct:.1f}%)",
                "package": heading,
                "exposure": exposure,
                "likelihood": "Medium",
                "severity": "Medium",
                "rag": "AMBER",
                "actions": actions,
            })

        # Pending variations — risk of value not being agreed
        if pending > 0:
            risks.append({
                "risk": f"{heading} — Pending variations of €{pending:,.0f} not yet agreed",
                "package": heading,
                "exposure": pending,
                "likelihood": "Medium",
                "severity": "Medium" if pending > 50000 else "Low",
                "rag": "AMBER",
                "actions": [
                    "Submit substantiation to client/EA for assessment",
                    "Escalate pending variations at next project meeting",
                    f"Prepare fallback position if €{pending:,.0f} is not agreed",
                ],
            })

        # Cost overrun vs budget
        if variance < 0 and abs(variance_pct) > 5 and rag != "RED":
            risks.append({
                "risk": f"{heading} — Anticipated cost exceeds budget by {abs(variance_pct):.1f}%",
                "package": heading,
                "exposure": abs(variance),
                "likelihood": "High",
                "severity": "Medium",
                "rag": "AMBER",
                "actions": [
                    "Review scope and identify value engineering opportunities",
                    "Check for over-measurement in subcontractor accounts",
                    "Negotiate cost reductions where possible",
                ],
            })

    # Movement-based risks
    if movement_data:
        for mover in movement_data.get("significant_movers", []):
            if mover["direction"] == "deteriorated":
                risks.append({
                    "risk": f"{mover['package']} — Margin deteriorated by {abs(mover['margin_movement_pct']):.1f}% this period",
                    "package": mover["package"],
                    "exposure": abs(mover["margin_movement_abs"]),
                    "likelihood": "High",
                    "severity": "High",
                    "rag": "RED",
                    "actions": [
                        f"Investigate cause of €{abs(mover['cost_movement']):,.0f} cost movement",
                        "Review subcontractor final accounts and commitments",
                        "Consider additional valuation opportunities",
                    ],
                })

    # De-duplicate by package — keep highest severity
    seen = {}
    unique_risks = []
    for r in risks:
        key = r["package"] + r["risk"][:30]
        severity_rank = {"High": 3, "Medium": 2, "Low": 1}
        if key not in seen or severity_rank.get(r["severity"], 0) > severity_rank.get(seen[key]["severity"], 0):
            seen[key] = r
    unique_risks = list(seen.values())

    # Sort by exposure descending
    unique_risks.sort(key=lambda r: r["exposure"], reverse=True)

    return unique_risks


def _suggest_actions(heading: str, margin_pct: float, variance: float,
                     pending: float, budget: float, anticipated_cost: float) -> list[str]:
    """Generate context-specific suggested actions for a package."""
    actions = []
    heading_lower = heading.lower()

    if margin_pct < 0:
        actions.append(f"Urgent review of {heading} — currently forecasting a loss")

    if "mechanical" in heading_lower or "electrical" in heading_lower or "hvac" in heading_lower:
        actions.append("Review M&E subcontractor account for over-measurement")
        actions.append("Identify value engineering opportunities with design team")
        if pending > 0:
            actions.append("Pursue pending M&E variation claims with client")
    elif "prelim" in heading_lower:
        actions.append("Review prelims burn rate against programme")
        actions.append("Negotiate prelims reduction if programme has been extended")
        actions.append("Check for recoverable prelims through variations")
    elif "external" in heading_lower:
        actions.append("Confirm external works scope against contract drawings")
        if pending > 0:
            actions.append(f"Agree pending variation of €{pending:,.0f} with client/EA")
    elif "substructure" in heading_lower:
        actions.append("Review ground conditions claims and additional works")
    elif "contingency" in heading_lower:
        actions.append("Review contingency drawdown and remaining allowance")
        actions.append("Ensure contingency is not being used to mask cost overruns")
    else:
        if variance < 0:
            actions.append(f"Review scope changes driving €{abs(variance):,.0f} overrun")
        actions.append("Review subcontractor final account and agree scope")

    if not actions:
        actions.append("Monitor closely and report any further movement")

    return actions[:3]  # Max 3 actions per risk


def get_priority_actions(risks: list[dict], max_actions: int = 5) -> list[str]:
    """Extract top priority actions from risk register."""
    all_actions = []
    for risk in risks:
        for action in risk.get("actions", []):
            if action not in all_actions:
                all_actions.append(action)
    return all_actions[:max_actions]
