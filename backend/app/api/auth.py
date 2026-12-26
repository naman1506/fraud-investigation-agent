from fastapi import APIRouter, Depends, Request, Response

from app.core.config import settings
from app.services.auth import COOKIE, Principal, SignIn, current, revoke, sign_in

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def cookie_name():
    return "__Host-" + COOKIE if settings.secure_cookies else COOKIE


@router.post("/login")
def login(body: SignIn, request: Request, response: Response) -> Principal:
    actor, token = sign_in(body)
    name = cookie_name()
    revoke(request.cookies.get(name))
    response.set_cookie(
        name,
        token,
        max_age=settings.session_hours * 3600,
        path="/",
        secure=settings.secure_cookies,
        httponly=True,
        samesite="strict",
    )
    return actor


@router.get("/session")
def me(actor: Principal = Depends(current)) -> Principal:
    return actor


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    name = cookie_name()
    revoke(request.cookies.get(name))
    response.delete_cookie(
        name, path="/", secure=settings.secure_cookies, httponly=True, samesite="strict"
    )
