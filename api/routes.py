"""
FastAPI API routes for CVR generation.
"""

import time
import io

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from api.models import (
    CVRRequest, CVRResponse, NarrativeRequest,
    PackageResult, SummaryResult, RiskResult,
    APIKeyCreate, APIKeyResponse, ErrorResponse,
)
from api.auth import validate_api_key, create_api_key, log_usage, get_usage_stats
from core.data_parser import parse_json_input
from core.cvr_engine import generate_cvr, calculate_summary
from core.risk_scorer import identify_risks, get_priority_actions
from core.narrative_generator import generate_executive_summary
from core.exporter import export_excel, export_pdf_summary
from core.movement_analyser import get_movement_summary


router = APIRouter(prefix="/api/v1")


@router.post("/cvr/generate", response_model=CVRResponse)
async def generate_cvr_endpoint(
    request: CVRRequest,
    key_info: dict = Depends(validate_api_key),
):
    """Generate a full CVR analysis from cost and value data."""
    start = time.time()

    # Parse input
    packages_data = {"packages": [p.model_dump() for p in request.packages]}
    cost_df, value_df = parse_json_input(packages_data)

    # Generate CVR
    cvr = generate_cvr(cost_df, value_df)
    summary = calculate_summary(cvr)

    # Movement analysis if previous data provided
    movement = None
    if request.previous_packages:
        prev_data = {"packages": [p.model_dump() for p in request.previous_packages]}
        prev_cost_df, prev_value_df = parse_json_input(prev_data)
        prev_cvr = generate_cvr(prev_cost_df, prev_value_df)
        movement_result = get_movement_summary(cvr, prev_cvr)
        movement = {
            "margin_movement": movement_result["margin_movement"],
            "margin_pct_movement": movement_result["margin_pct_movement"],
            "significant_movers": movement_result["significant_movers"],
        }

    # Risks
    risks = identify_risks(cvr, summary)

    # Narrative
    red_amber = cvr[cvr["RAG"].isin(["RED", "AMBER"])]
    ra_list = [
        {"heading": r["Cost Heading"], "rag": r["RAG"],
         "margin_pct": r["Margin %"], "variance": r["Variance"]}
        for _, r in red_amber.iterrows()
    ]
    narrative = generate_executive_summary(
        summary, project_name=request.project_name,
        currency=request.currency, red_amber_packages=ra_list,
    )

    # Build response
    package_results = []
    for _, row in cvr.iterrows():
        package_results.append(PackageResult(
            cost_heading=row["Cost Heading"],
            budget=row["Budget"],
            anticipated_final_value=row["Anticipated Final Value"],
            anticipated_final_cost=row["Anticipated Final Cost"],
            total_contract_value=row["Total Contract Value"],
            variance=row["Variance"],
            variance_pct=round(row["Variance %"], 1),
            margin=row["Margin"],
            margin_pct=round(row["Margin %"], 1),
            cost_to_date=row["Cost to Date"],
            value_to_date=row["Value to Date"],
            cost_completion_pct=round(row["Cost Completion %"], 1),
            rag=row["RAG"],
        ))

    risk_results = [
        RiskResult(
            risk=r["risk"], package=r["package"], exposure=r["exposure"],
            likelihood=r["likelihood"], severity=r["severity"],
            actions=r.get("actions", []),
        )
        for r in risks
    ]

    elapsed = int((time.time() - start) * 1000)
    log_usage(key_info["key"], "/cvr/generate", elapsed)

    return CVRResponse(
        project_name=request.project_name,
        currency=request.currency,
        summary=SummaryResult(**{k: v for k, v in summary.items()
                                  if k in SummaryResult.model_fields}),
        packages=package_results,
        risks=risk_results,
        narrative=narrative,
        movement=movement,
    )


@router.post("/cvr/narrative")
async def generate_narrative_endpoint(
    request: NarrativeRequest,
    key_info: dict = Depends(validate_api_key),
):
    """Generate AI narrative commentary from CVR numbers."""
    start = time.time()

    summary = {
        "total_anticipated_final_value": request.total_anticipated_final_value,
        "total_anticipated_final_cost": request.total_anticipated_final_cost,
        "total_margin": request.total_margin,
        "total_margin_pct": request.total_margin_pct,
        "total_variance": request.total_variance,
        "total_variance_pct": request.total_variance_pct,
        "overall_rag": request.overall_rag,
        "red_packages": 0,
        "amber_packages": 0,
    }

    narrative = generate_executive_summary(
        summary, project_name=request.project_name,
        currency=request.currency,
        red_amber_packages=request.red_amber_packages,
    )

    elapsed = int((time.time() - start) * 1000)
    log_usage(key_info["key"], "/cvr/narrative", elapsed)

    return {"narrative": narrative}


@router.post("/cvr/export/excel")
async def export_excel_endpoint(
    request: CVRRequest,
    key_info: dict = Depends(validate_api_key),
):
    """Generate and download Excel CVR workbook."""
    start = time.time()

    packages_data = {"packages": [p.model_dump() for p in request.packages]}
    cost_df, value_df = parse_json_input(packages_data)
    cvr = generate_cvr(cost_df, value_df)
    summary = calculate_summary(cvr)
    risks = identify_risks(cvr, summary)

    project_info = {
        "project_name": request.project_name,
        "reporting_period": request.reporting_period,
        "prepared_by": "",
    }

    buffer = export_excel(cvr, summary, project_info, currency=request.currency, risks=risks)

    elapsed = int((time.time() - start) * 1000)
    log_usage(key_info["key"], "/cvr/export/excel", elapsed)

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=CVR_{request.project_name}.xlsx"},
    )


@router.post("/cvr/export/pdf")
async def export_pdf_endpoint(
    request: CVRRequest,
    key_info: dict = Depends(validate_api_key),
):
    """Generate and download PDF executive summary."""
    start = time.time()

    packages_data = {"packages": [p.model_dump() for p in request.packages]}
    cost_df, value_df = parse_json_input(packages_data)
    cvr = generate_cvr(cost_df, value_df)
    summary = calculate_summary(cvr)
    risks = identify_risks(cvr, summary)
    priority_actions = get_priority_actions(risks)

    narrative = generate_executive_summary(
        summary, project_name=request.project_name, currency=request.currency,
    )

    project_info = {
        "project_name": request.project_name,
        "reporting_period": request.reporting_period,
        "prepared_by": "",
    }

    buffer = export_pdf_summary(
        cvr, summary, project_info, narrative=narrative,
        risks=risks, priority_actions=priority_actions, currency=request.currency,
    )

    elapsed = int((time.time() - start) * 1000)
    log_usage(key_info["key"], "/cvr/export/pdf", elapsed)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=CVR_{request.project_name}.pdf"},
    )


@router.get("/cvr/template")
async def get_template():
    """Download the CVR input template."""
    from core.data_parser import STANDARD_HEADINGS
    import json

    template = {
        "packages": [
            {
                "cost_heading": heading,
                "budget": 0,
                "cost_to_date": 0,
                "committed_cost": 0,
                "anticipated_final_cost": 0,
                "original_contract_value": 0,
                "approved_variations": 0,
                "pending_variations": 0,
                "value_to_date": 0,
                "anticipated_final_value": 0,
            }
            for heading in STANDARD_HEADINGS
        ]
    }

    return template


@router.post("/auth/key", response_model=APIKeyResponse)
async def create_key(request: APIKeyCreate):
    """Create a new API key."""
    result = create_api_key(request.email)
    return APIKeyResponse(**result)


@router.get("/auth/usage")
async def get_usage(key_info: dict = Depends(validate_api_key)):
    """Get API usage statistics."""
    return get_usage_stats(key_info["key"])
