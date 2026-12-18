from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.jwt import create_access_token
from app.core.security import hash_password
from app.database.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.google import (
    GoogleAuthenticationNotConfiguredError,
    GoogleTokenVerificationError,
    verify_google_credential,
)
from app.modules.auth.schemas import (
    AccessTokenResponse,
    CurrentUserResponse,
    GoogleLoginRequest,
    RegisteredUserResponse,
    RegisteredWorkspaceResponse,
    UserLoginRequest,
    UserRegistrationRequest,
    UserRegistrationResponse,
)
from app.modules.auth.service import (
    GoogleAccountLinkRequiredError,
    InactiveGoogleUserError,
    UserAlreadyExistsError,
    authenticate_google_user,
    authenticate_user,
    register_user,
)
from app.modules.users.models import User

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


@router.post(
    "/login",
    response_model=AccessTokenResponse,
    status_code=status.HTTP_200_OK,
)
def login(
    payload: UserLoginRequest,
    db: Session = Depends(get_db),
) -> AccessTokenResponse:
    """Authenticate a user and return an access token."""

    user = authenticate_user(
        db=db,
        email=str(payload.email),
        password=payload.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(str(user.id))

    return AccessTokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    status_code=status.HTTP_200_OK,
)
def get_authenticated_user(
    current_user: User = Depends(get_current_user),
) -> CurrentUserResponse:
    """Return the currently authenticated user's profile."""

    return current_user

@router.post(
    "/google",
    response_model=AccessTokenResponse,
    status_code=status.HTTP_200_OK,
)
def google_login(
    payload: GoogleLoginRequest,
    db: Session = Depends(get_db),
) -> AccessTokenResponse:
    """Authenticate a user through Google Identity Services."""

    try:
        subject, email = verify_google_credential(
            payload.credential
        )

    except GoogleAuthenticationNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is currently unavailable.",
        ) from exc

    except GoogleTokenVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google authentication failed.",
        ) from exc

    try:
        user = authenticate_google_user(
            db=db,
            subject=subject,
            email=email,
        )

    except GoogleAccountLinkRequiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except InactiveGoogleUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive.",
        ) from exc

    access_token = create_access_token(str(user.id))

    return AccessTokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )
