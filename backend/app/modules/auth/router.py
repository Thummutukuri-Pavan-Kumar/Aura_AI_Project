from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.database.session import get_db
from app.modules.auth.schemas import (
    RegisteredUserResponse,
    RegisteredWorkspaceResponse,
    UserRegistrationRequest,
    UserRegistrationResponse,
)
from app.modules.auth.service import (
    UserAlreadyExistsError,
    register_user,
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=UserRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: UserRegistrationRequest,
    db: Session = Depends(get_db),
) -> UserRegistrationResponse:
    """Register a user and create their personal workspace."""

    hashed_password = hash_password(payload.password)

    try:
        user, workspace = register_user(
            db=db,
            email=str(payload.email),
            hashed_password=hashed_password,
        )
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return UserRegistrationResponse(
        user=RegisteredUserResponse.model_validate(user),
        workspace=RegisteredWorkspaceResponse.model_validate(workspace),
    )
