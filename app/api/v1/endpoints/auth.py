from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.password_reset import (
    PasswordResetConfirm,
    PasswordResetMessage,
    PasswordResetRequest,
)
from app.schemas.user import (
    LoginRequest,
    LoginResponse,
    UserProfileUpdate,
    UserResponse,
)
from app.services.password_reset_service import (
    RESET_REQUEST_MESSAGE,
    password_reset_service,
)
from app.services.user_service import EmailAlreadyInUse, user_service

router = APIRouter()


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(User).where(User.email == str(payload.email).lower())
    )
    user = result.scalar_one_or_none()
    if not user or not user.is_active or not verify_password(
        payload.password, user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Adresse e-mail ou mot de passe incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {
        "access_token": create_access_token(user.id, user.role),
        "user": UserResponse.model_validate(user),
        "role": user.role,
    }


@router.post("/password-reset/request", response_model=PasswordResetMessage)
async def request_password_reset(
    payload: PasswordResetRequest,
    db: AsyncSession = Depends(get_db),
):
    await password_reset_service.request_reset(db, str(payload.email))
    return {"message": RESET_REQUEST_MESSAGE}


@router.post("/password-reset/confirm", response_model=PasswordResetMessage)
async def confirm_password_reset(
    payload: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
):
    await password_reset_service.confirm_reset(
        db,
        payload.token,
        payload.password,
    )
    return {"message": "Votre mot de passe a été réinitialisé."}


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserResponse)
async def update_me(
    payload: UserProfileUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await user_service.update_profile(
            db,
            user,
            payload.model_dump(exclude_unset=True),
        )
    except EmailAlreadyInUse as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
