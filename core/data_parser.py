"""
Data Parser — Handles reading and validating uploaded CSV/Excel files.
Normalises column names and validates required fields.
"""

import pandas as pd
import io
from typing import Optional

# Expected columns
REQUIRED_COST_COLS = [
    "Cost Heading", "Budget", "Cost to Date", "Committed Cost", "Anticipated Final Cost"
]
REQUIRED_VALUE_COLS = [
    "Cost Heading", "Original Contract Value", "Approved Variations",
    "Pending Variations", "Value to Date", "Anticipated Final Value"
]

# Standard cost headings for template
STANDARD_HEADINGS = [
    "Substructure",
    "Superstructure / Frame",
    "Envelope / Cladding",
    "Internal Walls & Partitions",
    "Doors",
    "Ceiling & Floor Finishes",
    "Mechanical (HVAC)",
    "Electrical",
    "Lifts",
    "External Works",
    "Preliminaries",
    "Design Fees",
    "Contingency",
    "OH&P",
]


# Column name aliases for fuzzy matching
COLUMN_ALIASES = {
    "cost heading": "Cost Heading",
    "work package": "Cost Heading",
    "package": "Cost Heading",
    "element": "Cost Heading",
    "trade": "Cost Heading",
    "description": "Cost Heading",
    "budget": "Budget",
    "original budget": "Budget",
    "tender allowance": "Budget",
    "cost to date": "Cost to Date",
    "costs to date": "Cost to Date",
    "ctd": "Cost to Date",
    "actual cost": "Cost to Date",
    "committed cost": "Committed Cost",
    "committed": "Committed Cost",
    "commitments": "Committed Cost",
    "anticipated final cost": "Anticipated Final Cost",
    "afc": "Anticipated Final Cost",
    "forecast final cost": "Anticipated Final Cost",
    "estimated final cost": "Anticipated Final Cost",
    "efc": "Anticipated Final Cost",
    "original contract value": "Original Contract Value",
    "contract value": "Original Contract Value",
    "ocv": "Original Contract Value",
    "tender value": "Original Contract Value",
    "approved variations": "Approved Variations",
    "approved vos": "Approved Variations",
    "agreed variations": "Approved Variations",
    "pending variations": "Pending Variations",
    "pending vos": "Pending Variations",
    "unagreed variations": "Pending Variations",
    "submitted variations": "Pending Variations",
    "value to date": "Value to Date",
    "vtd": "Value to Date",
    "valued to date": "Value to Date",
    "certified to date": "Value to Date",
    "anticipated final value": "Anticipated Final Value",
    "afv": "Anticipated Final Value",
    "forecast final value": "Anticipated Final Value",
    "estimated final value": "Anticipated Final Value",
}


def normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Try to map uploaded column names to expected names."""
    df = df.copy()
    new_cols = {}
    for col in df.columns:
        col_lower = col.strip().lower()
        if col_lower in COLUMN_ALIASES:
            new_cols[col] = COLUMN_ALIASES[col_lower]
        else:
            new_cols[col] = col.strip()
    df.rename(columns=new_cols, inplace=True)
    return df


def parse_file(uploaded_file, file_type: str = "auto") -> pd.DataFrame:
    """
    Parse an uploaded file (CSV or Excel) into a DataFrame.
    file_type: 'csv', 'excel', or 'auto' (detect from name).
    """
    if hasattr(uploaded_file, "name"):
        name = uploaded_file.name.lower()
    else:
        name = ""

    if file_type == "auto":
        if name.endswith(".csv"):
            file_type = "csv"
        elif name.endswith((".xlsx", ".xls")):
            file_type = "excel"
        else:
            # Try CSV first
            file_type = "csv"

    try:
        if file_type == "csv":
            df = pd.read_csv(uploaded_file)
        else:
            df = pd.read_excel(uploaded_file)
    except Exception as e:
        raise ValueError(f"Could not read file: {e}")

    df = normalise_columns(df)
    # Drop completely empty rows
    df.dropna(how="all", inplace=True)

    return df


def validate_cost_data(df: pd.DataFrame) -> tuple[bool, list[str]]:
    """Validate that cost data has required columns."""
    missing = [c for c in REQUIRED_COST_COLS if c not in df.columns]
    if missing:
        return False, [f"Missing column: {c}" for c in missing]
    # Check for data
    if len(df) == 0:
        return False, ["No data rows found"]
    return True, []


def validate_value_data(df: pd.DataFrame) -> tuple[bool, list[str]]:
    """Validate that value data has required columns."""
    missing = [c for c in REQUIRED_VALUE_COLS if c not in df.columns]
    if missing:
        return False, [f"Missing column: {c}" for c in missing]
    if len(df) == 0:
        return False, ["No data rows found"]
    return True, []


def parse_json_input(data: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Parse JSON API input into cost and value DataFrames.
    Expected format:
    {
        "packages": [
            {
                "cost_heading": "...",
                "budget": 100000,
                "cost_to_date": 80000,
                "committed_cost": 95000,
                "anticipated_final_cost": 98000,
                "original_contract_value": 110000,
                "approved_variations": 5000,
                "pending_variations": 2000,
                "value_to_date": 90000,
                "anticipated_final_value": 115000
            },
            ...
        ]
    }
    """
    packages = data.get("packages", [])
    if not packages:
        raise ValueError("No packages provided in input data")

    cost_records = []
    value_records = []

    for pkg in packages:
        cost_records.append({
            "Cost Heading": pkg.get("cost_heading", "Unknown"),
            "Budget": pkg.get("budget", 0),
            "Cost to Date": pkg.get("cost_to_date", 0),
            "Committed Cost": pkg.get("committed_cost", 0),
            "Anticipated Final Cost": pkg.get("anticipated_final_cost", 0),
        })
        value_records.append({
            "Cost Heading": pkg.get("cost_heading", "Unknown"),
            "Original Contract Value": pkg.get("original_contract_value", 0),
            "Approved Variations": pkg.get("approved_variations", 0),
            "Pending Variations": pkg.get("pending_variations", 0),
            "Value to Date": pkg.get("value_to_date", 0),
            "Anticipated Final Value": pkg.get("anticipated_final_value", 0),
        })

    return pd.DataFrame(cost_records), pd.DataFrame(value_records)


def generate_template_df() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate empty template DataFrames with standard headings."""
    cost_df = pd.DataFrame({
        "Cost Heading": STANDARD_HEADINGS,
        "Budget": [0] * len(STANDARD_HEADINGS),
        "Cost to Date": [0] * len(STANDARD_HEADINGS),
        "Committed Cost": [0] * len(STANDARD_HEADINGS),
        "Anticipated Final Cost": [0] * len(STANDARD_HEADINGS),
    })
    value_df = pd.DataFrame({
        "Cost Heading": STANDARD_HEADINGS,
        "Original Contract Value": [0] * len(STANDARD_HEADINGS),
        "Approved Variations": [0] * len(STANDARD_HEADINGS),
        "Pending Variations": [0] * len(STANDARD_HEADINGS),
        "Value to Date": [0] * len(STANDARD_HEADINGS),
        "Anticipated Final Value": [0] * len(STANDARD_HEADINGS),
    })
    return cost_df, value_df
