"""
AI Prompt Templates — All prompts for GPT-4 narrative generation.
Never hardcode prompts elsewhere; import from here.
"""

EXECUTIVE_SUMMARY_PROMPT = """You are a senior Quantity Surveyor preparing a Cost Value Reconciliation (CVR) report for a Commercial Director. Write a professional executive summary (3-4 sentences) based on the following data.

Project: {project_name}
Reporting Period: {reporting_period}
Currency: {currency}

Overall Metrics:
- Total Anticipated Final Value: {currency_symbol}{total_afv:,.0f}
- Total Anticipated Final Cost: {currency_symbol}{total_afc:,.0f}
- Overall Margin: {currency_symbol}{total_margin:,.0f} ({margin_pct:.1f}%)
- Overall Variance vs Budget: {currency_symbol}{total_variance:,.0f} ({variance_pct:.1f}%)
- Overall RAG Status: {overall_rag}

{movement_context}

RED/AMBER Packages:
{red_amber_summary}

Write in a professional, direct tone. No bullet points — flowing sentences. Mention specific figures. End with an overall commercial health assessment. Do not use the word "delve" or "leverage"."""

PACKAGE_COMMENTARY_PROMPT = """You are a senior Quantity Surveyor. Write 2-3 sentences of professional commentary for this cost heading in a CVR report.

Package: {package_name}
RAG Status: {rag}
Budget: {currency_symbol}{budget:,.0f}
Anticipated Final Cost: {currency_symbol}{afc:,.0f}
Anticipated Final Value: {currency_symbol}{afv:,.0f}
Margin: {currency_symbol}{margin:,.0f} ({margin_pct:.1f}%)
Variance vs Budget: {currency_symbol}{variance:,.0f} ({variance_pct:.1f}%)
Cost to Date: {currency_symbol}{ctd:,.0f}
{movement_context}

Write direct, professional commentary. Include specific figures. Suggest a recommended action. Do not use "delve" or "leverage"."""

CD_QUESTIONS_PROMPT = """You are a senior Quantity Surveyor preparing for a Commercial Director review meeting. Based on the following CVR data, predict the top 5 questions the Commercial Director will ask, and draft suggested answers.

Project: {project_name}
Overall Margin: {margin_pct:.1f}% ({currency_symbol}{total_margin:,.0f})
Overall RAG: {overall_rag}

RED/AMBER Packages:
{red_amber_detail}

{movement_context}

Top Risks:
{risk_summary}

For each question:
1. Write the question as a CD would actually ask it (direct, sometimes pointed)
2. Write a suggested answer (2-3 sentences, specific, with figures, professional but not defensive)

Format as:
Q1: [question]
A1: [answer]

Q2: [question]
A2: [answer]

... up to Q5.

Tone: direct, senior-level commercial conversation. The CD cares about margin protection, risk exposure, and what actions are being taken. Do not use "delve" or "leverage"."""

PORTFOLIO_SUMMARY_PROMPT = """You are a Commercial Director reviewing a portfolio of construction projects. Write a brief portfolio health summary (3-4 sentences) based on:

Total Portfolio Value: {currency_symbol}{total_value:,.0f}
Total Portfolio Cost: {currency_symbol}{total_cost:,.0f}
Blended Margin: {blended_margin:.1f}%
Projects: {total_projects}
GREEN: {green_count} | AMBER: {amber_count} | RED: {red_count}
Total Risk Exposure: {currency_symbol}{risk_exposure:,.0f}

Worst performing: {worst_project} at {worst_margin:.1f}%
Best performing: {best_project} at {best_margin:.1f}%

Write professionally. Identify where commercial attention is needed. Do not use "delve" or "leverage"."""

TREND_COMMENTARY_PROMPT = """You are a senior Quantity Surveyor analysing trends across multiple CVR reporting periods. Based on the following data, write trend commentary.

Package: {package_name}
Monthly margins: {margin_history}
Trend: {trend_direction}
Current Margin: {current_margin:.1f}%
{deterioration_note}

Write 1-2 sentences of professional trend commentary. If deteriorating, note the concern. If stabilised after deterioration, acknowledge the corrective action. If improving, note positively. Use specific numbers. Do not use "delve" or "leverage"."""

BENCHMARK_COMMENTARY_PROMPT = """You are a senior Quantity Surveyor comparing project performance against industry benchmarks. Write a brief note (1-2 sentences).

Package: {package_name}
Package Margin: {package_margin:.1f}%
Industry Benchmark Range: {benchmark_min:.1f}% - {benchmark_max:.1f}%
Sector: {sector}
Status: {benchmark_status} average

Be direct and factual. If below benchmark, suggest investigation. Do not use "delve" or "leverage"."""

RISK_REGISTER_PROMPT = """Based on the following CVR risks, write a brief risk summary paragraph (2-3 sentences) for the executive report.

Risks:
{risk_list}

Total risk exposure: {currency_symbol}{total_exposure:,.0f}
Number of RED packages: {red_count}
Number of AMBER packages: {amber_count}

Write professionally. Prioritise the highest exposure risks. Do not use "delve" or "leverage"."""

CASH_FLOW_COMMENTARY_PROMPT = """You are a senior QS reviewing the cash flow forecast for a construction project. Write 2-3 sentences of commentary.

Project: {project_name}
Total Anticipated Final Cost: {currency_symbol}{total_afc:,.0f}
Cost to Date: {currency_symbol}{ctd:,.0f}
Remaining Cost: {currency_symbol}{remaining:,.0f}
Peak monthly spend: {currency_symbol}{peak_spend:,.0f} in {peak_month}
Months remaining: {months_remaining}
Average monthly spend (remaining): {currency_symbol}{avg_monthly:,.0f}

Identify the peak cash demand period and any concerns. Do not use "delve" or "leverage"."""
