from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..api_schemas import LoginIn, RegisterIn, UserOut
from ..database import get_db
from ..deps import current_user
from ..models import User
from ..security import (
    clear_session_cookie,
    hash_password,
    login_limiter,
    needs_rehash,
    set_session_cookie,
    verify_password,
    waste_time,
)

router = APIRouter(prefix="/api/auth", tags=["autenticação"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(data: RegisterIn, response: Response, db: Session = Depends(get_db)):
    user = User(name=data.name, email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # e-mail único: vale mesmo com dois cadastros simultâneos
        db.rollback()
        raise HTTPException(status_code=409, detail="Já existe uma conta com este e-mail.")
    set_session_cookie(response, user.id)
    return user


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = request.client.host if request.client else "desconhecido"
    key = f"{ip}|{data.email}"
    if login_limiter.is_blocked(key):
        raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde alguns minutos e tente de novo.")

    user = db.scalar(select(User).where(User.email == data.email))
    if user is None:
        waste_time(data.password)
        valid = False
    else:
        valid = verify_password(user.password_hash, data.password)

    if not valid:
        login_limiter.register_failure(key)
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos.")

    login_limiter.reset(key)
    if needs_rehash(user.password_hash):  # parâmetros do Argon2 foram atualizados
        user.password_hash = hash_password(data.password)
        db.commit()
    set_session_cookie(response, user.id)
    return user


@router.post("/logout", status_code=204)
def logout():
    response = Response(status_code=204)
    clear_session_cookie(response)
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
