"""Liveness only: no database, filesystem, or frontend dependencies."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/healthz", response_model=HealthResponse, operation_id="getHealth", tags=["health"])
async def health() -> HealthResponse:
    return HealthResponse()
