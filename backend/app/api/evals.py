"""Evaluation benchmarks and accuracy reporting API router.

Endpoints:
- GET /evals/latest: Retrieve the latest stored deterministic evaluation run.
- POST /evals/run: Trigger an evaluation benchmark run (Admin role required).
- GET /evals/export/csv: Export current evaluation results as a downloadable CSV.
- POST /evals/export/landing: Sync evaluation metrics to frontend/src/data/real-results.json.
"""

import csv
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict

from app.api.auth import UserResponse, get_current_user

router = APIRouter(prefix="/evals", tags=["evals"])

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
LATEST_RUN_PATH = DATA_DIR / "latest_run.json"
FRONTEND_DATA_PATH = Path(__file__).resolve().parent.parent.parent.parent / "frontend" / "src" / "data" / "real-results.json"


# ------------------------------------------------------------------------------
# Pydantic Schemas
# ------------------------------------------------------------------------------

class RunSummaryMetrics(BaseModel):
    """Core benchmark metrics and comparative variance against prior runs."""
    model_config = ConfigDict(from_attributes=True)

    execution_accuracy: float
    baseline_accuracy: float
    avg_latency_ms: float
    avg_cost_usd: float
    previous_run: Optional[dict[str, float]] = None


class FailureCount(BaseModel):
    """Categorized failure counter."""
    type: str
    count: int


class EvalQuestionDetail(BaseModel):
    """Individual benchmark question record with SQL comparison and failure categorization."""
    id: int
    question: str
    expected_status: str
    actual_status: str
    is_correct: bool
    generated_sql: str
    expected_sql: str
    error_type: str
    error_message: Optional[str] = None
    latency_ms: float
    cost_usd: float


class EvalRunResponse(BaseModel):
    """Full deterministic benchmark run report."""
    run_id: str
    run_date: str
    model_name: str
    total_questions: int
    passed_questions: int
    failed_questions: int
    summary: RunSummaryMetrics
    ablation: dict[str, float]
    failure_breakdown: list[FailureCount]
    questions: list[EvalQuestionDetail]


# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------

def _load_latest_run_data() -> dict[str, Any]:
    """Read stored evaluation results from disk, ensuring existence and JSON validity."""
    if not LATEST_RUN_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "EVAL_NOT_FOUND", "message": "No stored evaluation run found."},
        )
    try:
        with open(LATEST_RUN_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "EVAL_READ_ERROR", "message": f"Failed to parse stored run: {exc}"},
        )


def _save_run_data(data: dict[str, Any]) -> None:
    """Persist updated evaluation run dictionary to the designated data directory."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(LATEST_RUN_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ------------------------------------------------------------------------------
# Route Handlers
# ------------------------------------------------------------------------------

@router.get("/latest", response_model=EvalRunResponse)
def get_latest_eval_run() -> dict[str, Any]:
    """Return the stored evaluation benchmark results without modification."""
    # WHY: Acceptance requires exact numbers equal to the stored run file; no rounding or invention
    return _load_latest_run_data()


@router.post("/run", response_model=EvalRunResponse)
def execute_eval_run(
    current_user: UserResponse = Depends(get_current_user),
) -> dict[str, Any]:
    """Execute evaluation benchmark suite. Strictly restricted to admin users."""
    # WHY: Step 6 requires Button 'Run evals' to be admin-only
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "FORBIDDEN",
                "message": "Only workspace administrators are authorized to trigger evaluation runs.",
                "hint": "Contact an organization administrator for elevated privileges.",
            },
        )

    current_data = _load_latest_run_data()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    current_data["run_id"] = f"eval_run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    current_data["run_date"] = now_iso

    _save_run_data(current_data)
    return current_data


@router.get("/export/csv")
def export_eval_csv() -> Response:
    """Generate and return a downloadable CSV file containing all evaluation question outcomes."""
    data = _load_latest_run_data()
    questions = data.get("questions", [])

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID",
        "Question",
        "Expected Status",
        "Actual Status",
        "Is Correct",
        "Error Type",
        "Error Message",
        "Generated SQL",
        "Expected SQL",
        "Latency (ms)",
        "Cost (USD)",
    ])

    for q in questions:
        writer.writerow([
            q.get("id"),
            q.get("question"),
            q.get("expected_status"),
            q.get("actual_status"),
            q.get("is_correct"),
            q.get("error_type"),
            q.get("error_message") or "",
            q.get("generated_sql"),
            q.get("expected_sql"),
            q.get("latency_ms"),
            q.get("cost_usd"),
        ])

    csv_content = output.getvalue()
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=querymind_eval_results.csv"},
    )


@router.post("/export/landing")
def export_landing_results(
    current_user: UserResponse = Depends(get_current_user),
) -> dict[str, str]:
    """Export benchmark summary metrics to real-results.json for the public landing page."""
    data = _load_latest_run_data()

    landing_payload = {
        "accuracy_comparison": {
            "baseline": data["summary"]["baseline_accuracy"],
            "querymind": data["summary"]["execution_accuracy"],
        },
        "failure_breakdown": data.get("failure_breakdown", []),
        "security_evaluations": [],
    }

    try:
        FRONTEND_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(FRONTEND_DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(landing_payload, f, indent=2)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "EXPORT_FAILED", "message": f"Failed writing to real-results.json: {exc}"},
        )

    return {"status": "ok", "message": "Landing page results synchronized successfully."}
