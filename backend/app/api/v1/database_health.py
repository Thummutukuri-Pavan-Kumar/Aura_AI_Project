from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.session import get_db

router = APIRouter(tags=["Database Health"])


class DatabaseHealthResponse(BaseModel):
    """Database health response."""

    status: Literal["healthy"]
    database: Literal["connected"]


@router.get(
    "/health/database",
    response_model=DatabaseHealthResponse,
)
def database_health_check(
    db: Session = Depends(get_db),
) -> DatabaseHealthResponse:
    """Check whether the application can communicate with PostgreSQL."""

    db.execute(text("SELECT 1"))

    return DatabaseHealthResponse(
        status="healthy",
        database="connected",
    )
