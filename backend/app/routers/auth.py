from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException

from app.db.models import AuthResponse, LoginRequest, RegisterRequest, UserOut
from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=201)
def register_user(
    payload: RegisterRequest,
    container: AppContainer = Depends(get_container),
) -> AuthResponse:
    try:
        return container.auth.register(
            name=payload.name,
            email=payload.email,
            password=payload.password,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/login", response_model=AuthResponse)
def login_user(
    payload: LoginRequest,
    container: AppContainer = Depends(get_container),
) -> AuthResponse:
    result = container.auth.login(email=payload.email, password=payload.password)
    if result is None:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return result


@router.get("/me", response_model=UserOut)
def get_current_user(
    authorization: str | None = Header(default=None),
    container: AppContainer = Depends(get_container),
) -> UserOut:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    token = authorization.split(" ", 1)[1].strip()
    user = container.auth.verify_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")
    return user
