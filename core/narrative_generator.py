"""
Narrative Generator — Uses Anthropic Claude Haiku to generate CVR narrative reports.
Falls back to template-based generation if no API key is configured.
"""

import os
from typing import Optional

from prompts.prompts import (
    EXECUTIVE_SUMMARY_PROMPT,
    PACKAGE_COMMENTARY_PROMPT,
    CD_QUESTIONS_PROMPT,
    PORTFOLIO_SUMMARY_PROMPT,
    TREND_COMMENTARY_PROMPT,
    BENCHMARK_COMMENTARY_PROMPT,
    RISK_REGISTER_PROMPT,
    CASH_FLOW_COMMENTARY_PROMPT,
)

# Claude Haiku model — cheapest and fastest Anthropic model
_MODEL = "claude-haiku-4-5-20250514"


def _get_client():
    """Get Anthropic client if API key is available."""
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        return None
    try:
        from anthropic import Anthropic
        return Anthropic(api_key=api_key)
    except ImportError:
        return None


def _call_ai(prompt: str, max_tokens: int = 1000) -> Optional[str]:
    """Call Anthropic Claude Haiku API. Returns None if unavailable."""
    client = _get_client()
    if client is None:
        return None
    try:
        response = client.messages.create(
            model=_MODEL,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        return response.content[0].text.strip()
    except Exception as e:
        print(f"AI generation error: {e}")
        return None


def _currency_symbol(currency: str) -> str:
    return {"EUR": "€", "GBP": "£", "USD": "$"}.get(currency, currency + " ")


# ---------------------------------------------------------------------------
# Template-based fallbacks (when no API key)
# ---------------------------------------------------------------------------
def _template_executive_summary(summary: dict, movement_data: dict = None,
                                 project_name: str = "Project", currency: str = "EUR") -> str:
    cs = _currency_symbol(currency)
    margin_pct = summary["total_margin_pct"]
    margin = summary["total_margin"]
    rag = summary["overall_rag"]

    health = "commercially healthy" if rag == "GREEN" else (
        "under commercial pressure" if rag == "AMBER" else "at commercial risk"
    )

    text = (
        f"The project is currently forecasting an overall margin of {margin_pct:.1f}% "
        f"({cs}{margin:,.0f}), with an anticipated final cost of {cs}{summary['total_anticipated_final_cost']:,.0f} "
        f"against an anticipated final value of {cs}{summary['total_anticipated_final_value']:,.0f}. "
    )

    if movement_data:
        mvmt = movement_data["margin_pct_movement"]
        direction = "improvement" if mvmt > 0 else "deterioration"
        text += (
            f"This represents a {direction} of {abs(mvmt):.1f}% from the previous reporting period. "
        )
        if movement_data["significant_movers"]:
            top = movement_data["significant_movers"][0]
            text += (
                f"The main driver of movement this period is {top['package']}, "
                f"where margin has {top['direction']} by {abs(top['margin_movement_pct']):.1f}%. "
            )

    text += (
        f"There are {summary['red_packages']} RED and {summary['amber_packages']} AMBER packages "
        f"requiring commercial attention. Overall, the project remains {health}."
    )
    return text


def _template_package_commentary(row: dict, currency: str = "EUR",
                                  movement_row: dict = None) -> str:
    cs = _currency_symbol(currency)
    heading = row["Cost Heading"]
    margin_pct = row["Margin %"]
    margin = row["Margin"]
    variance = row["Variance"]
    afc = row["Anticipated Final Cost"]
    budget = row["Budget"]

    text = f"{heading}: Currently forecasting a margin of {margin_pct:.1f}% ({cs}{margin:,.0f}). "

    if variance < 0:
        text += (
            f"The anticipated final cost of {cs}{afc:,.0f} exceeds the budget of {cs}{budget:,.0f} "
            f"by {cs}{abs(variance):,.0f} ({abs(row.get('Variance %', 0)):.1f}%). "
        )
    else:
        text += (
            f"The package is tracking {cs}{variance:,.0f} under budget. "
        )

    if movement_row:
        cost_mvmt = movement_row.get("Cost Movement", 0)
        if abs(cost_mvmt) > 0:
            direction = "increase" if cost_mvmt > 0 else "decrease"
            text += f"Cost has moved by {cs}{abs(cost_mvmt):,.0f} ({direction}) since last period. "

    if margin_pct < 0:
        text += "Recommended action: urgent review of subcontractor account and cost forecast."
    elif margin_pct < 3:
        text += "Recommended action: monitor closely and review scope for cost savings."
    else:
        text += "No immediate action required; continue to monitor."

    return text


# ---------------------------------------------------------------------------
# Public generation functions
# ---------------------------------------------------------------------------
def generate_executive_summary(
    summary: dict,
    movement_data: dict = None,
    project_name: str = "Project",
    reporting_period: str = "",
    currency: str = "EUR",
    red_amber_packages: list = None,
) -> str:
    """Generate executive summary using AI or template fallback."""
    cs = _currency_symbol(currency)

    # Build movement context
    movement_context = ""
    if movement_data:
        mvmt = movement_data["margin_pct_movement"]
        movement_context = (
            f"Movement from last period: Margin moved {'+' if mvmt > 0 else ''}{mvmt:.1f}% "
            f"({cs}{movement_data['margin_movement']:,.0f})\n"
            f"Packages improved: {movement_data['packages_improved']}\n"
            f"Packages deteriorated: {movement_data['packages_deteriorated']}"
        )

    # Build RED/AMBER summary
    ra_summary = ""
    if red_amber_packages:
        for pkg in red_amber_packages:
            ra_summary += f"- {pkg['heading']} ({pkg['rag']}): Margin {pkg['margin_pct']:.1f}%, Variance {cs}{pkg['variance']:,.0f}\n"

    prompt = EXECUTIVE_SUMMARY_PROMPT.format(
        project_name=project_name,
        reporting_period=reporting_period,
        currency=currency,
        currency_symbol=cs,
        total_afv=summary["total_anticipated_final_value"],
        total_afc=summary["total_anticipated_final_cost"],
        total_margin=summary["total_margin"],
        margin_pct=summary["total_margin_pct"],
        total_variance=summary["total_variance"],
        variance_pct=summary["total_variance_pct"],
        overall_rag=summary["overall_rag"],
        movement_context=movement_context or "No previous period data available.",
        red_amber_summary=ra_summary or "None",
    )

    result = _call_ai(prompt)
    if result:
        return result
    return _template_executive_summary(summary, movement_data, project_name, currency)


def generate_package_commentary(
    row: dict,
    currency: str = "EUR",
    movement_row: dict = None,
) -> str:
    """Generate commentary for a single package."""
    cs = _currency_symbol(currency)

    movement_context = ""
    if movement_row:
        cost_mvmt = movement_row.get("Cost Movement", 0)
        margin_mvmt = movement_row.get("Margin % Movement", 0)
        movement_context = (
            f"Movement from last period: Cost moved {cs}{cost_mvmt:,.0f}, "
            f"Margin moved {'+' if margin_mvmt > 0 else ''}{margin_mvmt:.1f}%"
        )

    prompt = PACKAGE_COMMENTARY_PROMPT.format(
        package_name=row["Cost Heading"],
        rag=row["RAG"],
        currency_symbol=cs,
        budget=row["Budget"],
        afc=row["Anticipated Final Cost"],
        afv=row["Anticipated Final Value"],
        margin=row["Margin"],
        margin_pct=row["Margin %"],
        variance=row["Variance"],
        variance_pct=row.get("Variance %", 0),
        ctd=row["Cost to Date"],
        movement_context=movement_context or "No previous period data available.",
    )

    result = _call_ai(prompt, max_tokens=300)
    if result:
        return result
    return _template_package_commentary(row, currency, movement_row)


def generate_cd_questions(
    summary: dict,
    cvr_df,
    risks: list,
    movement_data: dict = None,
    project_name: str = "Project",
    currency: str = "EUR",
) -> str:
    """Generate predicted Commercial Director questions."""
    cs = _currency_symbol(currency)

    # Build RED/AMBER detail
    red_amber = cvr_df[cvr_df["RAG"].isin(["RED", "AMBER"])]
    detail = ""
    for _, row in red_amber.iterrows():
        detail += (
            f"- {row['Cost Heading']} ({row['RAG']}): Margin {row['Margin %']:.1f}%, "
            f"AFC {cs}{row['Anticipated Final Cost']:,.0f}, Variance {cs}{row['Variance']:,.0f}\n"
        )

    movement_context = ""
    if movement_data:
        for mover in movement_data.get("significant_movers", []):
            movement_context += (
                f"- {mover['package']}: margin {mover['direction']} by {abs(mover['margin_movement_pct']):.1f}%\n"
            )

    risk_summary = ""
    for r in risks[:5]:
        risk_summary += f"- {r['risk']} (Exposure: {cs}{r['exposure']:,.0f})\n"

    prompt = CD_QUESTIONS_PROMPT.format(
        project_name=project_name,
        margin_pct=summary["total_margin_pct"],
        currency_symbol=cs,
        total_margin=summary["total_margin"],
        overall_rag=summary["overall_rag"],
        red_amber_detail=detail or "None",
        movement_context=movement_context or "No movement data available.",
        risk_summary=risk_summary or "No significant risks identified.",
    )

    result = _call_ai(prompt, max_tokens=1500)
    if result:
        return result

    # Template fallback
    return _template_cd_questions(summary, cvr_df, risks, movement_data, cs)


def _template_cd_questions(summary, cvr_df, risks, movement_data, cs):
    """Template-based CD questions when no AI is available."""
    questions = []
    red_pkgs = cvr_df[cvr_df["RAG"] == "RED"]
    amber_pkgs = cvr_df[cvr_df["RAG"] == "AMBER"]

    # Question about overall margin
    questions.append({
        "q": f"What's driving the overall margin of {summary['total_margin_pct']:.1f}%? Are you comfortable with that number?",
        "a": (
            f"The overall margin stands at {summary['total_margin_pct']:.1f}% ({cs}{summary['total_margin']:,.0f}). "
            f"We have {summary['red_packages']} RED and {summary['amber_packages']} AMBER packages. "
            f"The main pressure points are being actively managed."
        ),
    })

    # Question about worst RED package
    if len(red_pkgs) > 0:
        worst = red_pkgs.loc[red_pkgs["Margin %"].idxmin()]
        questions.append({
            "q": f"Talk me through {worst['Cost Heading']}. Why is it RED?",
            "a": (
                f"{worst['Cost Heading']} is forecasting a margin of {worst['Margin %']:.1f}% ({cs}{worst['Margin']:,.0f}). "
                f"The anticipated final cost of {cs}{worst['Anticipated Final Cost']:,.0f} exceeds budget by "
                f"{cs}{abs(worst['Variance']):,.0f}. We are reviewing the subcontractor account and exploring "
                f"value engineering options."
            ),
        })

    # Movement question
    if movement_data and movement_data.get("significant_movers"):
        mover = movement_data["significant_movers"][0]
        questions.append({
            "q": f"What happened with {mover['package']} this month?",
            "a": (
                f"{mover['package']} margin has {mover['direction']} by {abs(mover['margin_movement_pct']):.1f}% "
                f"this period, driven by a cost movement of {cs}{abs(mover['cost_movement']):,.0f}. "
                f"We are investigating the specific cost drivers."
            ),
        })

    # Risk question
    if risks:
        total_exposure = sum(r["exposure"] for r in risks[:3])
        questions.append({
            "q": "What's your total risk exposure and what are you doing about it?",
            "a": (
                f"The top 3 risks carry a combined exposure of {cs}{total_exposure:,.0f}. "
                f"Key actions include reviewing subcontractor accounts, pursuing pending variations, "
                f"and monitoring packages showing consecutive deterioration."
            ),
        })

    # Forecast question
    questions.append({
        "q": "Where do you see the final outturn landing?",
        "a": (
            f"Based on current forecasts, the project is tracking an anticipated final cost of "
            f"{cs}{summary['total_anticipated_final_cost']:,.0f} against a value of "
            f"{cs}{summary['total_anticipated_final_value']:,.0f}. We expect the margin to remain "
            f"around {summary['total_margin_pct']:.1f}% barring any unforeseen issues."
        ),
    })

    text = ""
    for i, qa in enumerate(questions[:5], 1):
        text += f"Q{i}: {qa['q']}\nA{i}: {qa['a']}\n\n"
    return text.strip()


def generate_portfolio_summary(portfolio: dict, currency: str = "EUR") -> str:
    """Generate portfolio health summary."""
    cs = _currency_symbol(currency)
    ranked = portfolio["projects_ranked"]
    worst = ranked[0] if ranked else None
    best = ranked[-1] if ranked else None

    prompt = PORTFOLIO_SUMMARY_PROMPT.format(
        currency_symbol=cs,
        total_value=portfolio["total_portfolio_value"],
        total_cost=portfolio["total_portfolio_cost"],
        blended_margin=portfolio["blended_margin_pct"],
        total_projects=len(ranked),
        green_count=portfolio["rag_counts"]["GREEN"],
        amber_count=portfolio["rag_counts"]["AMBER"],
        red_count=portfolio["rag_counts"]["RED"],
        risk_exposure=portfolio["total_risk_exposure"],
        worst_project=worst["project_name"] if worst else "N/A",
        worst_margin=worst["summary"]["total_margin_pct"] if worst else 0,
        best_project=best["project_name"] if best else "N/A",
        best_margin=best["summary"]["total_margin_pct"] if best else 0,
    )

    result = _call_ai(prompt)
    if result:
        return result

    # Template fallback
    return (
        f"The portfolio of {len(ranked)} projects carries a blended margin of "
        f"{portfolio['blended_margin_pct']:.1f}% across a total value of {cs}{portfolio['total_portfolio_value']:,.0f}. "
        f"There are {portfolio['rag_counts']['RED']} RED and {portfolio['rag_counts']['AMBER']} AMBER projects "
        f"requiring attention, with a total risk exposure of {cs}{portfolio['total_risk_exposure']:,.0f}. "
        f"Commercial focus should be directed at the underperforming projects."
    )


def generate_trend_commentary(
    package_name: str, margin_history: list, trend: str,
    current_margin: float, deterioration_note: str = "",
) -> str:
    """Generate trend commentary for a package."""
    cs = "€"
    prompt = TREND_COMMENTARY_PROMPT.format(
        package_name=package_name,
        margin_history=", ".join(f"{m:.1f}%" for m in margin_history),
        trend_direction=trend,
        current_margin=current_margin,
        deterioration_note=deterioration_note,
    )

    result = _call_ai(prompt, max_tokens=200)
    if result:
        return result

    if trend == "deteriorating":
        return (
            f"{package_name} has shown a deteriorating trend over recent periods, "
            f"with margin declining from {margin_history[0]:.1f}% to {current_margin:.1f}%. "
            f"Immediate investigation and corrective action recommended."
        )
    elif trend == "stabilised":
        return (
            f"{package_name} margin has stabilised at {current_margin:.1f}% following earlier deterioration. "
            f"Continue to monitor."
        )
    else:
        return f"{package_name} is tracking a margin of {current_margin:.1f}% with a stable trend."


def generate_cash_flow_commentary(
    project_name: str, total_afc: float, ctd: float, remaining: float,
    peak_spend: float, peak_month: str, months_remaining: int,
    avg_monthly: float, currency: str = "EUR",
) -> str:
    """Generate cash flow forecast commentary."""
    cs = _currency_symbol(currency)
    prompt = CASH_FLOW_COMMENTARY_PROMPT.format(
        project_name=project_name,
        currency_symbol=cs,
        total_afc=total_afc,
        ctd=ctd,
        remaining=remaining,
        peak_spend=peak_spend,
        peak_month=peak_month,
        months_remaining=months_remaining,
        avg_monthly=avg_monthly,
    )

    result = _call_ai(prompt, max_tokens=300)
    if result:
        return result

    return (
        f"The remaining projected spend of {cs}{remaining:,.0f} is to be distributed over "
        f"{months_remaining} months, with an average monthly requirement of {cs}{avg_monthly:,.0f}. "
        f"Peak cash demand is forecast for {peak_month} at {cs}{peak_spend:,.0f}. "
        f"Ensure adequate cash flow provisions are in place for this period."
    )
