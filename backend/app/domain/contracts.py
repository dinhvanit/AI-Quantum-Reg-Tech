from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Provenance(BaseModel):
    source_type: Literal["workbook", "user_registry"]
    source_reference: str
    data_version: str
    as_of_date: date | None = None
    status: Literal["demo", "pending_data"]


class UniverseEntry(BaseModel):
    ticker: str
    name: str | None = None
    exchange: str | None = None
    subsector: str | None = None
    availability: Literal["analysis_ready", "pending_data"]
    missing_required_fields: list[str] = Field(default_factory=list)
    source_reference: str
    provenance: Provenance


class CompanyPage(BaseModel):
    items: list[UniverseEntry]
    companies: list[dict]
    next_cursor: str | None
    limit: int
    total: int
    provenance: Provenance


class RegisterCompany(BaseModel):
    ticker: str = Field(min_length=1, max_length=12)
    source_reference: str = Field(min_length=1, max_length=500)
    source_version: str | None = Field(default=None, max_length=100)


class OsintScanRequest(BaseModel):
    tickers: list[str] = Field(min_length=1, max_length=4)
    # Date range is used for current monitoring; year remains for older API callers.
    from_date: date | None = None
    to_date: date | None = None
    year: int | None = Field(default=None, ge=2000, le=2100)


class QuboOptions(BaseModel):
    mode: Literal["equal", "hybrid"] = "equal"
    cardinality: int | None = Field(default=None, ge=1, le=160)
    solver: Literal["auto", "exact", "sa", "qaoa"] = "auto"
    candidate_limit: int = Field(default=12, ge=3, le=160)
    min_weight: float = Field(default=0.02, ge=0.0, le=0.4)
    layers: int = Field(default=2, ge=1, le=5)
    restarts: int = Field(default=3, ge=1, le=20)
    maxiter: int = Field(default=180, ge=20, le=1000)
    shots: int = Field(default=2000, ge=100, le=20000)
    sa_steps: int = Field(default=20000, ge=1000, le=200000)
    sa_restarts: int = Field(default=4, ge=1, le=20)
    mixer: Literal["xy", "standard"] = "xy"
    seed: int = Field(default=2026, ge=0)
    penalty: float | None = Field(default=None, gt=0)


class PortfolioOptimizeRequest(BaseModel):
    # The current dataset includes 2026; availability is checked against engine records.
    data_year: int = Field(ge=2021)
    tickers: list[str] = Field(min_length=3, max_length=160)
    gamma: float = Field(ge=0, le=1)
    delta: float = Field(ge=0, le=1)
    accepted_osint_levels: dict[str, int] = Field(default_factory=dict)
    method: Literal["markowitz", "qubo"] = "markowitz"
    qubo: QuboOptions | None = None


class DocumentLine(BaseModel):
    page: int = Field(ge=1, le=500)
    text: str = Field(min_length=1, max_length=1200)
    source: Literal["text", "ocr"]


class PrivateDocumentExtractRequest(BaseModel):
    lines: list[DocumentLine] = Field(min_length=1, max_length=500)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatbotRequest(BaseModel):
    provider: Literal["auto", "gemini", "groq"] = "auto"
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)
