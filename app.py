"""
CVR AI — Streamlit Web Application
AI-powered Cost Value Reconciliation for Construction Projects.

Built by Saif Ali Khan — QS + Data Science
"""

import os
import sys
import json
import io

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np

# Ensure imports work
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def style_map(styler, func, **kwargs):
    """Compat wrapper: pandas >= 2.1 renamed applymap to map."""
    try:
        return styler.map(func, **kwargs)
    except AttributeError:
        return styler.applymap(func, **kwargs)


from core.cvr_engine import (
    generate_cvr, calculate_summary, classify_rag, rag_color,
    compare_benchmarks, generate_cash_flow, INDUSTRY_BENCHMARKS,
    aggregate_portfolio, analyse_trends, analyse_package_trends, detect_deterioration,
)
from core.data_parser import (
    parse_file, validate_cost_data, validate_value_data,
    generate_template_df, STANDARD_HEADINGS,
)
from core.movement_analyser import get_movement_summary
from core.risk_scorer import identify_risks, get_priority_actions
from core.narrative_generator import (
    generate_executive_summary, generate_package_commentary,
    generate_cd_questions, generate_trend_commentary,
    generate_cash_flow_commentary,
)
from core.exporter import export_excel, export_pdf_summary, export_pdf_full

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="CVR AI — Cost Value Reconciliation",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    /* Global */
    .block-container { padding-top: 1rem; max-width: 1200px; }

    /* Header */
    .cvr-header {
        background: linear-gradient(135deg, #1a2332 0%, #2d3748 100%);
        padding: 2rem 2.5rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        color: white;
    }
    .cvr-header h1 { color: white; margin: 0 0 0.3rem 0; font-size: 1.8rem; }
    .cvr-header p { color: #94a3b8; margin: 0; font-size: 0.95rem; }

    /* Metric cards */
    .metric-card {
        background: white;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 1.2rem;
        text-align: center;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06);
        color: #1a2332 !important;
    }
    .metric-card .label { font-size: 0.72rem; color: #64748b !important; text-transform: uppercase;
        letter-spacing: 0.05em; margin-bottom: 0.3rem; }
    .metric-card .value { font-size: 1.5rem; font-weight: 700; color: #1a2332 !important; }
    .metric-card .sub { font-size: 0.8rem; color: #94a3b8 !important; margin-top: 0.2rem; }

    /* RAG badges */
    .rag-green { background: #dcfce7; color: #166534; padding: 2px 10px; border-radius: 20px;
        font-weight: 600; font-size: 0.75rem; }
    .rag-amber { background: #fef3c7; color: #92400e; padding: 2px 10px; border-radius: 20px;
        font-weight: 600; font-size: 0.75rem; }
    .rag-red { background: #fee2e2; color: #991b1b; padding: 2px 10px; border-radius: 20px;
        font-weight: 600; font-size: 0.75rem; }

    /* Stat boxes on landing */
    .stat-box {
        background: rgba(255,255,255,0.08);
        border: 1px solid rgba(255,255,255,0.15);
        border-radius: 10px;
        padding: 1.5rem;
        text-align: center;
    }
    .stat-box .number { font-size: 2.2rem; font-weight: 800; color: #60a5fa !important; }
    .stat-box .desc { font-size: 0.85rem; color: #94a3b8 !important; margin-top: 0.3rem; }

    /* Narrative card */
    .narrative-card {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-left: 4px solid #3b82f6;
        border-radius: 8px;
        padding: 1.5rem;
        margin: 1rem 0;
        color: #1e293b !important;
    }
    .narrative-card * {
        color: #1e293b !important;
    }

    /* Section headers */
    .section-header {
        font-size: 1.1rem;
        font-weight: 700;
        color: #1a2332 !important;
        margin: 1.5rem 0 0.8rem 0;
        padding-bottom: 0.4rem;
        border-bottom: 2px solid #e2e8f0;
    }

    /* Hide streamlit defaults */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    .stDeployButton {display: none;}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Session state defaults
# ---------------------------------------------------------------------------
def init_state():
    defaults = {
        "page": "landing",
        "cvr": None,
        "summary": None,
        "cost_df": None,
        "value_df": None,
        "movement_data": None,
        "prev_cvr": None,
        "risks": None,
        "narrative": None,
        "package_commentaries": {},
        "project_info": {},
        "currency": "EUR",
        # Portfolio mode
        "portfolio_mode": False,
        "portfolio_projects": [],
        # Trend analysis
        "historical_data": [],
        # Enhancements
        "cd_questions": None,
        "cash_flow_df": None,
        "benchmark_df": None,
        "sample_loaded": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def fmt(value, currency="EUR"):
    """Format currency value."""
    cs = {"EUR": "€", "GBP": "£", "USD": "$"}.get(currency, currency)
    if abs(value) >= 1_000_000:
        return f"{cs}{value/1_000_000:,.2f}m"
    elif abs(value) >= 1_000:
        return f"{cs}{value:,.0f}"
    else:
        return f"{cs}{value:,.0f}"


def rag_badge(rag):
    """Return HTML RAG badge."""
    cls = {"GREEN": "rag-green", "AMBER": "rag-amber", "RED": "rag-red"}.get(rag, "")
    return f'<span class="{cls}">{rag}</span>'


def load_sample_data():
    """Load built-in sample data."""
    base = os.path.dirname(os.path.abspath(__file__))

    cost_df = pd.read_csv(os.path.join(base, "sample_data", "sample_cost_data.csv"))
    value_df = pd.read_csv(os.path.join(base, "sample_data", "sample_value_data.csv"))
    prev_cost_df = pd.read_csv(os.path.join(base, "sample_data", "sample_cost_data_last_month.csv"))
    prev_value_df = pd.read_csv(os.path.join(base, "sample_data", "sample_value_data_last_month.csv"))

    with open(os.path.join(base, "templates", "sample_data.json")) as f:
        project_info = json.load(f)

    return cost_df, value_df, prev_cost_df, prev_value_df, project_info


def process_cvr(cost_df, value_df, prev_cost_df=None, prev_value_df=None,
                project_info=None, currency="EUR"):
    """Run the full CVR pipeline and store results in session state."""
    cvr = generate_cvr(cost_df, value_df)
    summary = calculate_summary(cvr)

    movement_data = None
    prev_cvr = None
    if prev_cost_df is not None and prev_value_df is not None:
        prev_cvr = generate_cvr(prev_cost_df, prev_value_df)
        movement_data = get_movement_summary(cvr, prev_cvr)

    risks = identify_risks(cvr, summary, movement_data)
    priority_actions = get_priority_actions(risks)

    # Narrative
    red_amber = cvr[cvr["RAG"].isin(["RED", "AMBER"])]
    ra_list = [
        {"heading": r["Cost Heading"], "rag": r["RAG"],
         "margin_pct": r["Margin %"], "variance": r["Variance"]}
        for _, r in red_amber.iterrows()
    ]
    narrative = generate_executive_summary(
        summary, movement_data=movement_data,
        project_name=project_info.get("project_name", "Project") if project_info else "Project",
        reporting_period=project_info.get("reporting_period", "") if project_info else "",
        currency=currency, red_amber_packages=ra_list,
    )

    # Package commentaries for RED and AMBER
    package_commentaries = {}
    for _, row in red_amber.iterrows():
        mvmt_row = None
        if movement_data:
            mvmt_df = movement_data.get("movement_df")
            if mvmt_df is not None:
                match = mvmt_df[mvmt_df["Cost Heading"] == row["Cost Heading"]]
                if len(match) > 0:
                    mvmt_row = match.iloc[0].to_dict()
        package_commentaries[row["Cost Heading"]] = generate_package_commentary(
            row.to_dict(), currency=currency, movement_row=mvmt_row,
        )

    # Store everything
    st.session_state.cvr = cvr
    st.session_state.summary = summary
    st.session_state.cost_df = cost_df
    st.session_state.value_df = value_df
    st.session_state.movement_data = movement_data
    st.session_state.prev_cvr = prev_cvr
    st.session_state.risks = risks
    st.session_state.narrative = narrative
    st.session_state.package_commentaries = package_commentaries
    st.session_state.project_info = project_info or {}
    st.session_state.currency = currency
    st.session_state.page = "dashboard"


# ---------------------------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### CVR AI")
    st.caption("Intelligent Cost Value Reconciliation")
    st.divider()

    if st.button("🏠 Home", use_container_width=True):
        st.session_state.page = "landing"
        st.rerun()

    if st.session_state.cvr is not None:
        if st.button("📊 Dashboard", use_container_width=True):
            st.session_state.page = "dashboard"
            st.rerun()

    if st.button("📈 Trend Analysis", use_container_width=True):
        st.session_state.page = "trends"
        st.rerun()

    st.divider()

    # Portfolio mode toggle
    st.session_state.portfolio_mode = st.toggle("📁 Portfolio Mode", value=st.session_state.portfolio_mode)

    st.divider()

    # Project settings
    st.markdown("**Project Settings**")
    st.session_state.currency = st.selectbox(
        "Currency", ["EUR", "GBP", "USD"],
        index=["EUR", "GBP", "USD"].index(st.session_state.currency),
    )

    sector = st.selectbox("Project Sector", list(INDUSTRY_BENCHMARKS.keys()), index=0)
    st.session_state.project_info["sector"] = sector

    st.divider()

    # How CVR Works
    with st.expander("ℹ️ How CVR Works"):
        st.markdown("""
        A **Cost Value Reconciliation** is the most important monthly financial report on a construction project.

        **The process:**
        1. **Budget** → Original tender allowances
        2. **Track Costs** → Record actual spend and commitments
        3. **Track Value** → Record valuations and variations
        4. **Calculate Margin** → Value minus Cost = Profit
        5. **Report** → Present to Commercial Director
        6. **Take Action** → Address RED/AMBER packages

        **RAG Ratings:**
        - 🟢 **GREEN**: Margin ≥ 5%
        - 🟡 **AMBER**: Margin 2–5%
        - 🔴 **RED**: Margin < 2% or negative
        """)

    st.divider()
    st.caption("Built by Saif Ali Khan")
    st.caption("QS · MSc Data Science")
    st.markdown("[LinkedIn](https://www.linkedin.com/in/saif-ali-b5b127172/)", unsafe_allow_html=False)


# ---------------------------------------------------------------------------
# LANDING PAGE
# ---------------------------------------------------------------------------
def render_landing():
    st.markdown("""
    <div class="cvr-header">
        <h1>CVR AI — Intelligent Cost Value Reconciliation</h1>
        <p>Generate your monthly CVR report in minutes, not weekends.
        AI-powered commercial reporting for construction projects.</p>
    </div>
    """, unsafe_allow_html=True)

    # Stats
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("""
        <div class="stat-box">
            <div class="number">31%</div>
            <div class="desc">Of commercial team time lost creating CVRs in spreadsheets</div>
        </div>
        """, unsafe_allow_html=True)
    with c2:
        st.markdown("""
        <div class="stat-box">
            <div class="number">88%</div>
            <div class="desc">Of spreadsheets contain errors</div>
        </div>
        """, unsafe_allow_html=True)
    with c3:
        st.markdown("""
        <div class="stat-box">
            <div class="number">Weekend Job</div>
            <div class="desc">What QSs call the monthly CVR process</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("")

    # Two paths
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### 🚀 Try with Sample Data")
        st.write("See a realistic €15M Dublin office project — instantly.")
        if st.button("Load Sample Project", type="primary", use_container_width=True):
            cost_df, value_df, prev_cost_df, prev_value_df, project_info = load_sample_data()
            process_cvr(cost_df, value_df, prev_cost_df, prev_value_df, project_info, "EUR")
            st.session_state.sample_loaded = True
            st.rerun()

    with col2:
        st.markdown("### 📂 Upload Your Data")
        st.write("Upload your own cost and value spreadsheets.")
        if st.button("Upload Data", use_container_width=True):
            st.session_state.page = "upload"
            st.rerun()

    # Download template
    st.markdown("---")
    st.markdown("### 📥 Download Template")
    st.write("Download our CVR input template with standard cost headings.")

    cost_tpl, value_tpl = generate_template_df()
    with io.BytesIO() as buf:
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            cost_tpl.to_excel(writer, sheet_name="Cost Data", index=False)
            value_tpl.to_excel(writer, sheet_name="Value Data", index=False)
        st.download_button(
            "⬇️ Download CVR Template (Excel)",
            buf.getvalue(),
            file_name="CVR_Template.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    # API section
    st.markdown("---")
    st.markdown("### 🔗 API Access")
    st.write("Integrate CVR AI into your own systems.")

    api_cols = st.columns(3)
    with api_cols[0]:
        st.markdown("**Free**")
        st.write("50 requests/month")
        st.write("$0/month")
    with api_cols[1]:
        st.markdown("**Basic**")
        st.write("500 requests/month")
        st.write("$29/month")
    with api_cols[2]:
        st.markdown("**Pro**")
        st.write("2,000 requests/month")
        st.write("$79/month")

    if st.button("View API Documentation →"):
        st.session_state.page = "api_docs"
        st.rerun()


# ---------------------------------------------------------------------------
# UPLOAD PAGE
# ---------------------------------------------------------------------------
def render_upload():
    st.markdown('<div class="section-header">Upload Project Data</div>', unsafe_allow_html=True)

    project_name = st.text_input("Project Name", value="My Project")
    reporting_period = st.text_input("Reporting Period", value="Month 1")
    prepared_by = st.text_input("Prepared By", value="")

    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### Cost Data")
        cost_file = st.file_uploader(
            "Upload cost data (CSV or Excel)",
            type=["csv", "xlsx", "xls"],
            key="cost_upload",
        )
        if cost_file:
            cost_df = parse_file(cost_file)
            valid, errors = validate_cost_data(cost_df)
            if valid:
                st.success(f"✓ {len(cost_df)} packages loaded")
                st.dataframe(cost_df.head(), use_container_width=True)
            else:
                for e in errors:
                    st.error(e)
                cost_df = None
        else:
            cost_df = None

    with col2:
        st.markdown("#### Value Data")
        value_file = st.file_uploader(
            "Upload value data (CSV or Excel)",
            type=["csv", "xlsx", "xls"],
            key="value_upload",
        )
        if value_file:
            value_df = parse_file(value_file)
            valid, errors = validate_value_data(value_df)
            if valid:
                st.success(f"✓ {len(value_df)} packages loaded")
                st.dataframe(value_df.head(), use_container_width=True)
            else:
                for e in errors:
                    st.error(e)
                value_df = None
        else:
            value_df = None

    # Previous month (optional)
    st.markdown("---")
    with st.expander("📅 Previous Month Data (Optional — enables Movement Analysis)"):
        pc1, pc2 = st.columns(2)
        with pc1:
            prev_cost_file = st.file_uploader("Previous cost data", type=["csv", "xlsx", "xls"], key="prev_cost")
            prev_cost_df = parse_file(prev_cost_file) if prev_cost_file else None
        with pc2:
            prev_value_file = st.file_uploader("Previous value data", type=["csv", "xlsx", "xls"], key="prev_value")
            prev_value_df = parse_file(prev_value_file) if prev_value_file else None

    st.markdown("---")

    if cost_df is not None and value_df is not None:
        if st.button("🚀 Generate CVR", type="primary", use_container_width=True):
            project_info = {
                "project_name": project_name,
                "reporting_period": reporting_period,
                "prepared_by": prepared_by,
                "sector": st.session_state.project_info.get("sector", "Commercial Office"),
            }
            process_cvr(
                cost_df, value_df,
                prev_cost_df, prev_value_df,
                project_info, st.session_state.currency,
            )
            st.rerun()
    else:
        st.info("Upload both cost and value data to generate your CVR.")


# ---------------------------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------------------------
def render_dashboard():
    cvr = st.session_state.cvr
    summary = st.session_state.summary
    movement_data = st.session_state.movement_data
    risks = st.session_state.risks
    narrative = st.session_state.narrative
    project_info = st.session_state.project_info
    currency = st.session_state.currency
    cs = {"EUR": "€", "GBP": "£", "USD": "$"}.get(currency, currency)

    # Header
    pname = project_info.get("project_name", "Project")
    period = project_info.get("reporting_period", "")
    st.markdown(f"""
    <div class="cvr-header">
        <h1>{pname}</h1>
        <p>Cost Value Reconciliation — {period}</p>
    </div>
    """, unsafe_allow_html=True)

    # Summary metrics
    c1, c2, c3, c4, c5 = st.columns(5)

    with c1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="label">Contract Value</div>
            <div class="value">{fmt(summary['total_contract_value'], currency)}</div>
            <div class="sub">incl. {cs}{summary['total_approved_variations']:,.0f} variations</div>
        </div>""", unsafe_allow_html=True)

    with c2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="label">Anticipated Final Cost</div>
            <div class="value">{fmt(summary['total_anticipated_final_cost'], currency)}</div>
            <div class="sub">{cs}{summary['total_cost_to_date']:,.0f} spent to date</div>
        </div>""", unsafe_allow_html=True)

    with c3:
        margin_color = rag_color(summary["overall_rag"])
        st.markdown(f"""
        <div class="metric-card">
            <div class="label">Overall Margin</div>
            <div class="value" style="color:{margin_color}">{summary['total_margin_pct']:.1f}%</div>
            <div class="sub">{fmt(summary['total_margin'], currency)}</div>
        </div>""", unsafe_allow_html=True)

    with c4:
        var_color = "#22c55e" if summary["total_variance"] >= 0 else "#ef4444"
        st.markdown(f"""
        <div class="metric-card">
            <div class="label">Variance vs Budget</div>
            <div class="value" style="color:{var_color}">{fmt(summary['total_variance'], currency)}</div>
            <div class="sub">{summary['total_variance_pct']:.1f}%</div>
        </div>""", unsafe_allow_html=True)

    with c5:
        rag = summary["overall_rag"]
        rag_bg = {"GREEN": "#dcfce7", "AMBER": "#fef3c7", "RED": "#fee2e2"}.get(rag, "#f1f5f9")
        rag_txt = {"GREEN": "#166534", "AMBER": "#92400e", "RED": "#991b1b"}.get(rag, "#333")
        st.markdown(f"""
        <div class="metric-card" style="background:{rag_bg}">
            <div class="label">RAG Status</div>
            <div class="value" style="color:{rag_txt}">{rag}</div>
            <div class="sub">{summary['red_packages']}R · {summary['amber_packages']}A · {summary['green_packages']}G</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("")

    # --- Tabs ---
    tabs = st.tabs([
        "📋 CVR Table", "📈 Charts", "🔄 Movement", "🤖 AI Narrative",
        "⚠️ Risks", "🎯 CD Questions", "📊 Benchmarks", "💰 Cash Flow",
    ])

    # ----- Tab 1: CVR Table -----
    with tabs[0]:
        st.markdown('<div class="section-header">CVR Detail by Package</div>', unsafe_allow_html=True)

        display_df = cvr[[
            "Cost Heading", "Budget", "Anticipated Final Value", "Anticipated Final Cost",
            "Variance", "Margin", "Margin %", "RAG",
        ]].copy()

        # Style the dataframe
        def style_rag(val):
            colors = {"GREEN": "background-color: #dcfce7", "AMBER": "background-color: #fef3c7", "RED": "background-color: #fee2e2"}
            return colors.get(val, "")

        def style_negative(val):
            if isinstance(val, (int, float)) and val < 0:
                return "color: #ef4444; font-weight: bold"
            return ""

        styled = display_df.style
        styled = style_map(styled, style_rag, subset=["RAG"])
        styled = style_map(styled, style_negative, subset=["Variance", "Margin"])
        styled = styled.format({
                "Budget": f"{cs}{{:,.0f}}",
                "Anticipated Final Value": f"{cs}{{:,.0f}}",
                "Anticipated Final Cost": f"{cs}{{:,.0f}}",
                "Variance": f"{cs}{{:,.0f}}",
                "Margin": f"{cs}{{:,.0f}}",
                "Margin %": "{:.1f}%",
            })

        st.dataframe(styled, use_container_width=True, height=550)

        # Expandable details per row
        st.markdown("**Click a package for details:**")
        for _, row in cvr.iterrows():
            with st.expander(f"{row['Cost Heading']} — {row['RAG']}"):
                dc1, dc2, dc3 = st.columns(3)
                dc1.metric("Budget", fmt(row["Budget"], currency))
                dc2.metric("AFC", fmt(row["Anticipated Final Cost"], currency))
                dc3.metric("Margin", f"{row['Margin %']:.1f}%")

                dc4, dc5, dc6 = st.columns(3)
                dc4.metric("Cost to Date", fmt(row["Cost to Date"], currency))
                dc5.metric("Value to Date", fmt(row["Value to Date"], currency))
                dc6.metric("Completion", f"{row['Cost Completion %']:.0f}%")

                if row["Cost Heading"] in st.session_state.package_commentaries:
                    st.info(st.session_state.package_commentaries[row["Cost Heading"]])

    # ----- Tab 2: Charts -----
    with tabs[1]:
        st.markdown('<div class="section-header">Visual Analysis</div>', unsafe_allow_html=True)

        # Budget vs AFC bar chart
        fig_bar = go.Figure()
        fig_bar.add_trace(go.Bar(
            name="Budget",
            x=cvr["Cost Heading"],
            y=cvr["Budget"],
            marker_color="#94a3b8",
        ))
        fig_bar.add_trace(go.Bar(
            name="Anticipated Final Cost",
            x=cvr["Cost Heading"],
            y=cvr["Anticipated Final Cost"],
            marker_color=cvr["RAG"].map(rag_color).tolist(),
        ))
        fig_bar.update_layout(
            title="Budget vs Anticipated Final Cost by Package",
            barmode="group",
            height=450,
            xaxis_tickangle=-45,
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        st.plotly_chart(fig_bar, use_container_width=True)

        ch1, ch2 = st.columns(2)

        with ch1:
            # Margin by package — horizontal bar chart sorted by margin %
            cvr_sorted = cvr.sort_values("Margin %", ascending=True)
            bar_colors = cvr_sorted["RAG"].map(rag_color).tolist()

            fig_margin = go.Figure(go.Bar(
                x=cvr_sorted["Margin %"],
                y=cvr_sorted["Cost Heading"],
                orientation="h",
                marker_color=bar_colors,
                text=cvr_sorted["Margin %"].apply(lambda x: f"{x:.1f}%"),
                textposition="outside",
            ))
            fig_margin.update_layout(
                title="Margin % by Package",
                height=max(400, len(cvr) * 32),
                template="plotly_white",
                xaxis_title="Margin %",
                xaxis=dict(zeroline=True, zerolinecolor="#94a3b8", zerolinewidth=2),
                showlegend=False,
                margin=dict(l=10),
            )
            st.plotly_chart(fig_margin, use_container_width=True)

        with ch2:
            # Pie chart
            fig_pie = px.pie(
                cvr, values="Anticipated Final Cost", names="Cost Heading",
                title="Cost Breakdown by Package",
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Set3,
            )
            fig_pie.update_layout(height=450, template="plotly_white")
            st.plotly_chart(fig_pie, use_container_width=True)

    # ----- Tab 3: Movement Analysis -----
    with tabs[2]:
        if movement_data:
            st.markdown('<div class="section-header">Movement Analysis — This Period</div>',
                        unsafe_allow_html=True)

            m1, m2, m3 = st.columns(3)
            mvmt_pct = movement_data["margin_pct_movement"]
            m1.metric("Margin Movement", f"{mvmt_pct:+.1f}%",
                       delta=f"{cs}{movement_data['margin_movement']:,.0f}")
            m2.metric("Packages Improved", movement_data["packages_improved"])
            m3.metric("Packages Deteriorated", movement_data["packages_deteriorated"])

            if movement_data["significant_movers"]:
                st.markdown("**Significant Movements (>2% margin shift):**")
                for mover in movement_data["significant_movers"]:
                    icon = "🔺" if mover["direction"] == "improved" else "🔻"
                    st.write(
                        f"{icon} **{mover['package']}**: Margin {mover['direction']} by "
                        f"{abs(mover['margin_movement_pct']):.1f}% "
                        f"(Cost: {cs}{mover['cost_movement']:+,.0f}, "
                        f"Value: {cs}{mover['value_movement']:+,.0f})"
                    )

            # Movement chart
            mvmt_df = movement_data["movement_df"]
            fig_mvmt = go.Figure()
            fig_mvmt.add_trace(go.Bar(
                name="Cost Movement",
                x=mvmt_df["Cost Heading"],
                y=mvmt_df["Cost Movement"],
                marker_color=mvmt_df["Cost Movement"].apply(
                    lambda x: "#ef4444" if x > 0 else "#22c55e"
                ).tolist(),
            ))
            fig_mvmt.update_layout(
                title="Cost Movement by Package",
                height=400,
                template="plotly_white",
                xaxis_tickangle=-45,
            )
            st.plotly_chart(fig_mvmt, use_container_width=True)
        else:
            st.info(
                "Upload both current and previous month data to see movement analysis. "
                "This is what separates a good CVR from a great one."
            )

    # ----- Tab 4: AI Narrative -----
    with tabs[3]:
        st.markdown('<div class="section-header">AI-Generated Narrative Report</div>',
                    unsafe_allow_html=True)

        # Executive summary
        st.markdown("#### Executive Summary")
        st.markdown(f'<div class="narrative-card">{narrative}</div>', unsafe_allow_html=True)

        if st.button("🔄 Regenerate Narrative"):
            red_amber = cvr[cvr["RAG"].isin(["RED", "AMBER"])]
            ra_list = [
                {"heading": r["Cost Heading"], "rag": r["RAG"],
                 "margin_pct": r["Margin %"], "variance": r["Variance"]}
                for _, r in red_amber.iterrows()
            ]
            new_narrative = generate_executive_summary(
                summary, movement_data=movement_data,
                project_name=project_info.get("project_name", "Project"),
                reporting_period=project_info.get("reporting_period", ""),
                currency=currency, red_amber_packages=ra_list,
            )
            st.session_state.narrative = new_narrative
            st.rerun()

        # Package commentary
        st.markdown("#### Package Commentary")
        commentaries = st.session_state.package_commentaries
        if commentaries:
            for heading, text in commentaries.items():
                rag = cvr[cvr["Cost Heading"] == heading]["RAG"].values
                rag_val = rag[0] if len(rag) > 0 else "AMBER"
                badge = rag_badge(rag_val)
                st.markdown(f"**{heading}** {badge}", unsafe_allow_html=True)
                st.markdown(f'<div class="narrative-card">{text}</div>', unsafe_allow_html=True)
        else:
            st.info("No RED or AMBER packages to comment on — all GREEN!")

    # ----- Tab 5: Risks -----
    with tabs[4]:
        st.markdown('<div class="section-header">Risk Register</div>', unsafe_allow_html=True)

        if risks:
            risk_df = pd.DataFrame([
                {
                    "Risk": r["risk"],
                    "Package": r["package"],
                    "Exposure": r["exposure"],
                    "Likelihood": r["likelihood"],
                    "Severity": r["severity"],
                    "RAG": r["rag"],
                }
                for r in risks
            ])

            st.dataframe(
                style_map(risk_df.style, style_rag, subset=["RAG"]).format({"Exposure": f"{cs}{{:,.0f}}"}),
                use_container_width=True,
            )

            st.markdown("#### Priority Actions")
            priority = get_priority_actions(risks)
            for i, action in enumerate(priority, 1):
                st.write(f"**{i}.** {action}")
        else:
            st.success("No significant risks identified.")

    # ----- Tab 6: CD Questions -----
    with tabs[5]:
        st.markdown('<div class="section-header">Prepare for Your Review Meeting</div>',
                    unsafe_allow_html=True)
        st.write("AI-predicted questions your Commercial Director will ask — with suggested answers.")

        if st.session_state.cd_questions is None or st.button("🎯 Generate CD Questions"):
            cd_q = generate_cd_questions(
                summary, cvr, risks, movement_data,
                project_name=project_info.get("project_name", "Project"),
                currency=currency,
            )
            st.session_state.cd_questions = cd_q

        if st.session_state.cd_questions:
            # Parse Q&A format
            lines = st.session_state.cd_questions.strip().split("\n")
            current_q = None
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                if line.startswith("Q") and ":" in line:
                    if current_q:
                        st.markdown("---")
                    st.markdown(f"**{line}**")
                    current_q = line
                elif line.startswith("A") and ":" in line:
                    st.markdown(f'<div class="narrative-card">{line}</div>', unsafe_allow_html=True)

    # ----- Tab 7: Benchmarks -----
    with tabs[6]:
        st.markdown('<div class="section-header">Industry Benchmarking</div>',
                    unsafe_allow_html=True)

        sector = project_info.get("sector", "Commercial Office")
        benchmark = INDUSTRY_BENCHMARKS.get(sector, {"min": 3.0, "max": 5.0, "label": sector})

        st.write(f"Comparing against **{benchmark['label']}** benchmarks: "
                 f"**{benchmark['min']:.1f}% — {benchmark['max']:.1f}%** margin range")

        bm_df = compare_benchmarks(cvr, sector)

        fig_bm = go.Figure()
        fig_bm.add_trace(go.Bar(
            name="Package Margin %",
            x=bm_df["Cost Heading"],
            y=bm_df["Margin %"],
            marker_color=bm_df["RAG"].map(rag_color).tolist(),
        ))
        fig_bm.add_hline(y=benchmark["min"], line_dash="dash", line_color="#f59e0b",
                          annotation_text=f"Min ({benchmark['min']}%)")
        fig_bm.add_hline(y=benchmark["max"], line_dash="dash", line_color="#22c55e",
                          annotation_text=f"Max ({benchmark['max']}%)")
        fig_bm.update_layout(
            title=f"Package Margins vs {benchmark['label']} Benchmark",
            height=400, template="plotly_white", xaxis_tickangle=-45,
        )
        st.plotly_chart(fig_bm, use_container_width=True)

        # Table
        bm_display = bm_df[["Cost Heading", "Margin %", "Benchmark Min %", "Benchmark Max %", "vs Benchmark", "Benchmark Status"]].copy()
        st.dataframe(bm_display.style.format({
            "Margin %": "{:.1f}%", "Benchmark Min %": "{:.1f}%",
            "Benchmark Max %": "{:.1f}%", "vs Benchmark": "{:+.1f}%",
        }), use_container_width=True)

    # ----- Tab 8: Cash Flow -----
    with tabs[7]:
        st.markdown('<div class="section-header">Cash Flow Forecast</div>', unsafe_allow_html=True)

        cf1, cf2, cf3 = st.columns(3)
        with cf1:
            start_date = st.date_input("Project Start", value=pd.Timestamp("2024-03-01"))
        with cf2:
            end_date = st.date_input("Expected Completion", value=pd.Timestamp("2026-06-30"))
        with cf3:
            current_month = st.text_input("Current Month (YYYY-MM)", value="2025-09")

        # Track input changes to auto-regenerate
        cf_key = f"{start_date}_{end_date}_{current_month}"
        inputs_changed = st.session_state.get("_cf_key") != cf_key

        # Auto-generate on first load with sample data, or when inputs change
        if (st.session_state.cash_flow_df is None and st.session_state.get("sample_loaded")) or inputs_changed:
            cf_df = generate_cash_flow(
                cvr,
                str(start_date), str(end_date), current_month,
            )
            st.session_state.cash_flow_df = cf_df
            st.session_state._cf_key = cf_key

        if st.button("📈 Generate Cash Flow Forecast"):
            cf_df = generate_cash_flow(
                cvr,
                str(start_date), str(end_date), current_month,
            )
            st.session_state.cash_flow_df = cf_df
            st.session_state._cf_key = cf_key

        if st.session_state.cash_flow_df is not None:
            cf_df = st.session_state.cash_flow_df

            # S-curve chart
            fig_scurve = go.Figure()
            fig_scurve.add_trace(go.Scatter(
                x=cf_df["Month"], y=cf_df["Planned Cumulative"],
                name="Planned", line=dict(color="#94a3b8", dash="dash"),
            ))
            fig_scurve.add_trace(go.Scatter(
                x=cf_df["Month"], y=cf_df["Actual Cumulative"],
                name="Actual", line=dict(color="#3b82f6", width=3),
            ))
            fig_scurve.add_trace(go.Scatter(
                x=cf_df["Month"], y=cf_df["Projected Cumulative"],
                name="Projected", line=dict(color="#f59e0b", dash="dot"),
            ))
            fig_scurve.update_layout(
                title="S-Curve: Planned vs Actual vs Projected",
                height=400, template="plotly_white",
                yaxis_title=f"Cumulative Cost ({cs})",
                legend=dict(orientation="h", yanchor="bottom", y=1.02),
            )
            st.plotly_chart(fig_scurve, use_container_width=True)

            # Monthly cash requirement
            fig_monthly = go.Figure()
            fig_monthly.add_trace(go.Bar(
                x=cf_df["Month"], y=cf_df["Cash Requirement"],
                marker_color="#3b82f6",
            ))
            peak_idx = cf_df["Cash Requirement"].idxmax()
            peak_month = cf_df.loc[peak_idx, "Month"]
            peak_val = cf_df.loc[peak_idx, "Cash Requirement"]
            fig_monthly.add_annotation(
                x=peak_month, y=peak_val,
                text=f"Peak: {cs}{peak_val:,.0f}",
                showarrow=True, arrowhead=2,
            )
            fig_monthly.update_layout(
                title="Monthly Cash Requirement",
                height=350, template="plotly_white",
                yaxis_title=f"Monthly Spend ({cs})",
            )
            st.plotly_chart(fig_monthly, use_container_width=True)

            # Commentary
            remaining = summary["total_anticipated_final_cost"] - summary["total_cost_to_date"]
            remaining_months = len(cf_df[cf_df["Projected Monthly"] > 0])
            avg_monthly = remaining / max(remaining_months, 1)

            commentary = generate_cash_flow_commentary(
                project_info.get("project_name", "Project"),
                summary["total_anticipated_final_cost"],
                summary["total_cost_to_date"],
                remaining, peak_val, peak_month,
                remaining_months, avg_monthly, currency,
            )
            st.markdown(f'<div class="narrative-card">{commentary}</div>', unsafe_allow_html=True)

    # --- Export buttons ---
    st.markdown("---")
    st.markdown('<div class="section-header">Export Reports</div>', unsafe_allow_html=True)

    ex1, ex2, ex3 = st.columns(3)

    with ex1:
        excel_buf = export_excel(
            cvr, summary, project_info,
            movement_data=movement_data, narrative=narrative,
            risks=risks, currency=currency,
        )
        st.download_button(
            "📥 Download Excel Workbook",
            excel_buf.getvalue(),
            file_name=f"CVR_{project_info.get('project_name', 'Project').replace(' ', '_')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    with ex2:
        priority_actions = get_priority_actions(risks) if risks else []
        pdf_summary_buf = export_pdf_summary(
            cvr, summary, project_info,
            narrative=narrative, risks=risks,
            movement_data=movement_data,
            priority_actions=priority_actions,
            currency=currency,
        )
        st.download_button(
            "📄 Download PDF Summary (1 Page)",
            pdf_summary_buf.getvalue(),
            file_name=f"CVR_Summary_{project_info.get('project_name', 'Project').replace(' ', '_')}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

    with ex3:
        pdf_full_buf = export_pdf_full(
            cvr, summary, project_info,
            narrative=narrative,
            package_commentaries=st.session_state.package_commentaries,
            risks=risks, movement_data=movement_data,
            priority_actions=priority_actions,
            currency=currency,
        )
        st.download_button(
            "📑 Download Full PDF Report",
            pdf_full_buf.getvalue(),
            file_name=f"CVR_Full_{project_info.get('project_name', 'Project').replace(' ', '_')}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )


# ---------------------------------------------------------------------------
# PORTFOLIO DASHBOARD
# ---------------------------------------------------------------------------
def render_portfolio():
    st.markdown("""
    <div class="cvr-header">
        <h1>Portfolio Dashboard</h1>
        <p>Multi-project CVR overview for Commercial Directors</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("#### Upload Project CVRs")
    st.write("Upload cost and value data for multiple projects to build a portfolio view.")

    # Add project
    with st.expander("➕ Add Project to Portfolio"):
        proj_name = st.text_input("Project Name", key="port_name")
        pc1, pc2 = st.columns(2)
        with pc1:
            port_cost = st.file_uploader("Cost Data", type=["csv", "xlsx"], key="port_cost")
        with pc2:
            port_value = st.file_uploader("Value Data", type=["csv", "xlsx"], key="port_value")

        if st.button("Add Project") and port_cost and port_value and proj_name:
            cost_df = parse_file(port_cost)
            value_df = parse_file(port_value)
            cvr = generate_cvr(cost_df, value_df)
            summ = calculate_summary(cvr)
            st.session_state.portfolio_projects.append({
                "project_name": proj_name,
                "cvr": cvr,
                "summary": summ,
            })
            st.success(f"Added {proj_name}")
            st.rerun()

    # Load sample portfolio
    if st.button("🎯 Load Sample Portfolio (3 Projects)"):
        cost_df, value_df, _, _, pinfo = load_sample_data()
        cvr1 = generate_cvr(cost_df, value_df)
        sum1 = calculate_summary(cvr1)

        # Create two more sample projects with varied margins
        cost2 = cost_df.copy()
        cost2["Anticipated Final Cost"] = cost2["Anticipated Final Cost"] * 1.05
        value2 = value_df.copy()
        cvr2 = generate_cvr(cost2, value2)
        sum2 = calculate_summary(cvr2)

        cost3 = cost_df.copy()
        cost3["Anticipated Final Cost"] = cost3["Anticipated Final Cost"] * 0.92
        value3 = value_df.copy()
        value3["Approved Variations"] = value3["Approved Variations"] * 2
        cvr3 = generate_cvr(cost3, value3)
        sum3 = calculate_summary(cvr3)

        st.session_state.portfolio_projects = [
            {"project_name": "Riverside Commercial Office", "cvr": cvr1, "summary": sum1},
            {"project_name": "Docklands Residential Tower", "cvr": cvr2, "summary": sum2},
            {"project_name": "Sandyford Business Park", "cvr": cvr3, "summary": sum3},
        ]
        st.rerun()

    # Show portfolio
    projects = st.session_state.portfolio_projects
    if projects:
        portfolio = aggregate_portfolio(projects)

        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Portfolio Value", fmt(portfolio["total_portfolio_value"]))
        p2.metric("Blended Margin", f"{portfolio['blended_margin_pct']:.1f}%")
        p3.metric("Projects",
                   f"{portfolio['rag_counts']['GREEN']}G · {portfolio['rag_counts']['AMBER']}A · {portfolio['rag_counts']['RED']}R")
        p4.metric("Risk Exposure", fmt(portfolio["total_risk_exposure"]))

        # Projects table
        st.markdown("#### Projects Ranked by Margin (Worst First)")
        for proj in portfolio["projects_ranked"]:
            rag = proj["summary"]["overall_rag"]
            badge = rag_badge(rag)
            with st.expander(f"{proj['project_name']} — {proj['summary']['total_margin_pct']:.1f}% {badge}"):
                s = proj["summary"]
                mc1, mc2, mc3 = st.columns(3)
                mc1.metric("Value", fmt(s["total_anticipated_final_value"]))
                mc2.metric("Cost", fmt(s["total_anticipated_final_cost"]))
                mc3.metric("Margin", f"{s['total_margin_pct']:.1f}%")

        # AI portfolio summary
        from core.narrative_generator import generate_portfolio_summary
        psummary = generate_portfolio_summary(portfolio, currency=st.session_state.currency)
        st.markdown(f'<div class="narrative-card">{psummary}</div>', unsafe_allow_html=True)
    else:
        st.info("Add projects or load the sample portfolio to see the multi-project view.")


# ---------------------------------------------------------------------------
# TREND ANALYSIS
# ---------------------------------------------------------------------------
def render_trends():
    st.markdown("""
    <div class="cvr-header">
        <h1>Trend Analysis</h1>
        <p>Track project performance over multiple reporting periods</p>
    </div>
    """, unsafe_allow_html=True)

    st.write("Upload CVR data for multiple months to track trends over time.")

    with st.expander("➕ Add Monthly Data"):
        month_label = st.text_input("Month/Year", value="2025-09", key="trend_month")
        tc1, tc2 = st.columns(2)
        with tc1:
            trend_cost = st.file_uploader("Cost Data", type=["csv", "xlsx"], key="trend_cost")
        with tc2:
            trend_value = st.file_uploader("Value Data", type=["csv", "xlsx"], key="trend_value")

        if st.button("Add Month") and trend_cost and trend_value:
            cost_df = parse_file(trend_cost)
            value_df = parse_file(trend_value)
            cvr = generate_cvr(cost_df, value_df)
            summ = calculate_summary(cvr)
            st.session_state.historical_data.append({
                "month": month_label,
                "cvr": cvr,
                "summary": summ,
            })
            st.success(f"Added {month_label}")
            st.rerun()

    if st.button("🎯 Load Sample Trend Data (6 Months)"):
        base_cost, base_value, _, _, _ = load_sample_data()
        historical = []
        for i, month in enumerate(["2025-04", "2025-05", "2025-06", "2025-07", "2025-08", "2025-09"]):
            c = base_cost.copy()
            v = base_value.copy()
            # Convert to float so multiplication doesn't fail on int64
            c["Anticipated Final Cost"] = c["Anticipated Final Cost"].astype(float)
            # Gradually deteriorate mechanical and improve substructure
            factor = 1 + (i * 0.008)
            c.loc[c["Cost Heading"] == "Mechanical (HVAC)", "Anticipated Final Cost"] *= factor
            c.loc[c["Cost Heading"] == "Substructure", "Anticipated Final Cost"] *= (1 - i * 0.003)
            # Electrical stabilises after month 4
            if i < 4:
                c.loc[c["Cost Heading"] == "Electrical", "Anticipated Final Cost"] *= (1 + i * 0.005)
            cvr = generate_cvr(c, v)
            summ = calculate_summary(cvr)
            historical.append({"month": month, "cvr": cvr, "summary": summ})
        st.session_state.historical_data = historical
        st.rerun()

    if len(st.session_state.historical_data) >= 2:
        trend_df = analyse_trends(st.session_state.historical_data)

        # Overall margin trend
        fig_trend = go.Figure()
        fig_trend.add_trace(go.Scatter(
            x=trend_df["Month"], y=trend_df["Total Margin %"],
            mode="lines+markers", line=dict(color="#3b82f6", width=3),
            marker=dict(size=10),
        ))
        fig_trend.update_layout(
            title="Overall Margin % Trend", height=350,
            template="plotly_white", yaxis_title="Margin %",
        )
        st.plotly_chart(fig_trend, use_container_width=True)

        # Per-package trends
        pkg_trends = analyse_package_trends(st.session_state.historical_data)
        warnings = detect_deterioration(pkg_trends)

        if warnings:
            st.markdown("#### ⚠️ Early Warning Flags")
            for w in warnings:
                if w["trend"] == "deteriorating":
                    st.warning(
                        f"**{w['package']}** has deteriorated for "
                        f"{w['consecutive_months']} consecutive months "
                        f"(current margin: {w['current_margin']:.1f}%)"
                    )
                elif w["trend"] == "stabilised":
                    st.info(
                        f"**{w['package']}** has stabilised at {w['current_margin']:.1f}% "
                        f"after earlier deterioration"
                    )

        # Package trend selector
        selected_pkg = st.selectbox("Select package for trend detail",
                                     pkg_trends["Cost Heading"].unique())
        pkg_data = pkg_trends[pkg_trends["Cost Heading"] == selected_pkg]

        fig_pkg = go.Figure()
        fig_pkg.add_trace(go.Scatter(
            x=pkg_data["Month"], y=pkg_data["Margin %"],
            mode="lines+markers",
            marker=dict(color=pkg_data["RAG"].map(rag_color).tolist(), size=12),
            line=dict(color="#64748b"),
        ))
        fig_pkg.update_layout(
            title=f"{selected_pkg} — Margin % Trend",
            height=350, template="plotly_white", yaxis_title="Margin %",
        )
        st.plotly_chart(fig_pkg, use_container_width=True)
    else:
        st.info("Add at least 2 months of data to see trends.")


# ---------------------------------------------------------------------------
# API DOCUMENTATION PAGE
# ---------------------------------------------------------------------------
def render_api_docs():
    st.markdown("""
    <div class="cvr-header">
        <h1>CVR AI — API Documentation</h1>
        <p>Integrate CVR analysis into your own systems</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### Base URL")
    st.code("https://your-server.com/api/v1")

    st.markdown("### Authentication")
    st.write("All API requests require an `X-API-Key` header.")
    st.code("curl -H 'X-API-Key: cvr_your_key_here' https://your-server.com/api/v1/cvr/template")

    st.markdown("### Endpoints")

    with st.expander("POST /cvr/generate — Generate full CVR"):
        st.markdown("**Request Body:**")
        st.code(json.dumps({
            "project_name": "My Project",
            "currency": "EUR",
            "packages": [{
                "cost_heading": "Substructure",
                "budget": 850000,
                "cost_to_date": 780000,
                "committed_cost": 820000,
                "anticipated_final_cost": 835000,
                "original_contract_value": 880000,
                "approved_variations": 15000,
                "pending_variations": 0,
                "value_to_date": 850000,
                "anticipated_final_value": 895000,
            }],
        }, indent=2), language="json")

        st.markdown("**Python Example:**")
        st.code("""
import requests

response = requests.post(
    "https://your-server.com/api/v1/cvr/generate",
    headers={"X-API-Key": "cvr_your_key_here"},
    json={
        "project_name": "My Project",
        "currency": "EUR",
        "packages": [...]
    }
)

data = response.json()
print(f"Margin: {data['summary']['total_margin_pct']}%")
print(f"RAG: {data['summary']['overall_rag']}")
""", language="python")

    with st.expander("POST /cvr/narrative — Generate AI narrative"):
        st.code("""
response = requests.post(
    "https://your-server.com/api/v1/cvr/narrative",
    headers={"X-API-Key": "cvr_your_key_here"},
    json={
        "project_name": "My Project",
        "total_anticipated_final_value": 15306000,
        "total_anticipated_final_cost": 14470000,
        "total_margin": 836000,
        "total_margin_pct": 5.46,
        "total_variance": 30000,
        "total_variance_pct": 0.21,
        "overall_rag": "GREEN"
    }
)
print(response.json()["narrative"])
""", language="python")

    with st.expander("POST /cvr/export/excel — Download Excel"):
        st.write("Same request body as `/cvr/generate`. Returns `.xlsx` file.")

    with st.expander("POST /cvr/export/pdf — Download PDF"):
        st.write("Same request body as `/cvr/generate`. Returns one-page PDF summary.")

    with st.expander("GET /cvr/template — Download input template"):
        st.write("Returns JSON template with standard cost headings.")

    st.markdown("### Pricing")

    pr1, pr2, pr3 = st.columns(3)
    with pr1:
        st.markdown("""
        #### Free
        - 50 requests/month
        - Full CVR analysis
        - AI narrative
        - **$0/month**
        """)
    with pr2:
        st.markdown("""
        #### Basic
        - 500 requests/month
        - Everything in Free
        - Excel + PDF exports
        - **$29/month**
        """)
    with pr3:
        st.markdown("""
        #### Pro
        - 2,000 requests/month
        - Everything in Basic
        - Priority support
        - **$79/month**
        """)


# ---------------------------------------------------------------------------
# ROUTER
# ---------------------------------------------------------------------------
page = st.session_state.page

if st.session_state.portfolio_mode and page in ("dashboard", "landing"):
    render_portfolio()
elif page == "landing":
    render_landing()
elif page == "upload":
    render_upload()
elif page == "dashboard":
    if st.session_state.cvr is not None:
        render_dashboard()

        # Trend analysis section (if data available)
        if st.session_state.historical_data:
            st.markdown("---")
            render_trends()
    else:
        st.session_state.page = "landing"
        st.rerun()
elif page == "api_docs":
    render_api_docs()
elif page == "trends":
    render_trends()
else:
    render_landing()
