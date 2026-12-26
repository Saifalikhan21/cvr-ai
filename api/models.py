"""
Pydantic models for API request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class PackageInput(BaseModel):
    cost_heading: str = Field(..., description="Name of the cost heading / work package")
    budget: float = Field(0, description="Original budget / tender allowance")
    cost_to_date: float = Field(0, description="Costs incurred to date")
    committed_cost: float = Field(0, description="Committed / contracted costs")
    anticipated_final_cost: float = Field(0, description="Forecast total cost at completion")
    original_contract_value: float = Field(0, description="Original contract value")
    approved_variations: float = Field(0, description="Value of approved variations")
    pending_variations: float = Field(0, description="Value of pending/submitted variations")
    value_to_date: float = Field(0, description="Value certified/earned to date")
    anticipated_final_value: float = Field(0, description="Forecast total value at completion")


class CVRRequest(BaseModel):
    project_name: str = Field("Project", description="Project name")
    currency: str = Field("EUR", description="Currency code (EUR, GBP, USD)")
    reporting_period: str = Field("", description="Reporting period description")
    packages: list[PackageInput] = Field(..., description="List of cost/value packages")
    previous_packages: Optional[list[PackageInput]] = Field(
        None, description="Previous period packages for movement analysis"
    )


class NarrativeRequest(BaseModel):
    project_name: str = Field("Project")
    currency: str = Field("EUR")
    reporting_period: str = Field("")
    total_anticipated_final_value: float
    total_anticipated_final_cost: float
    total_margin: float
    total_margin_pct: float
    total_variance: float
    total_variance_pct: float
    overall_rag: str
    red_amber_packages: Optional[list[dict]] = None


class RAGStatus(str, Enum):
    GREEN = "GREEN"
    AMBER = "AMBER"
    RED = "RED"


class PackageResult(BaseModel):
    cost_heading: str
    budget: float
    anticipated_final_value: float
    anticipated_final_cost: float
    total_contract_value: float
    variance: float
    variance_pct: float
    margin: float
    margin_pct: float
    cost_to_date: float
    value_to_date: float
    cost_completion_pct: float
    rag: str


class SummaryResult(BaseModel):
    total_budget: float
    total_contract_value: float
    total_anticipated_final_value: float
    total_anticipated_final_cost: float
    total_original_value: float = 0
    total_approved_variations: float = 0
    total_pending_variations: float = 0
    total_cost_to_date: float = 0
    total_value_to_date: float = 0
    total_remaining_cost: float = 0
    total_remaining_value: float = 0
    total_margin: float
    total_margin_pct: float
    total_variance: float
    total_variance_pct: float
    overall_rag: str
    red_packages: int
    amber_packages: int
    green_packages: int


class RiskResult(BaseModel):
    risk: str
    package: str
    exposure: float
    likelihood: str
    severity: str
    actions: list[str]


class CVRResponse(BaseModel):
    project_name: str
    currency: str
    summary: SummaryResult
    packages: list[PackageResult]
    risks: list[RiskResult]
    narrative: Optional[str] = None
    movement: Optional[dict] = None


class APIKeyCreate(BaseModel):
    email: str = Field(..., description="Email address for API key")


class APIKeyResponse(BaseModel):
    api_key: str
    email: str
    tier: str
    requests_remaining: int


class ErrorResponse(BaseModel):
    error: str
    detail: str
