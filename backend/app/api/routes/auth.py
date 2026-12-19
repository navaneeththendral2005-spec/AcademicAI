from fastapi import APIRouter, Depends, Request, Response

from app.core.config import COOKIE_SECURE, SESSION_COOKIE, SESSION_TTL_SECONDS
from app.schemas.auth import Credentials, UserResponse
from app.services import auth_service


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(credentials: Credentials):
    user = auth_service.register(credentials.email, credentials.password)
    return {"id": user["id"], "email": user["email"]}


@router.post("/login", response_model=UserResponse)
def login(credentials: Credentials, response: Response):
    user, token = auth_service.login(credentials.email, credentials.password)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/",
    )
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    auth_service.logout(request)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=COOKIE_SECURE, samesite="strict")


@router.get("/me", response_model=UserResponse)
def me(user=Depends(auth_service.current_user)):
    return user
