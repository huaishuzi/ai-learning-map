"""认证路由：注册 / 登录（签发 JWT）/ 获取当前用户。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models as models
from app.core.security import (
    create_access_token,
    get_current_user,
    get_password_hash,
    verify_password,
)
from app.database import get_db
from app.schemas import Token, UserOut, UserRegister

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201, summary="用户注册")
def register(req: UserRegister, db: Session = Depends(get_db)):
    # 用户名唯一
    if db.scalar(select(models.User).where(models.User.username == req.username)):
        raise HTTPException(status_code=400, detail="用户名已存在")
    # 邮箱唯一（若填写）
    if req.email and db.scalar(select(models.User).where(models.User.email == req.email)):
        raise HTTPException(status_code=400, detail="邮箱已被注册")

    user = models.User(
        username=req.username,
        email=req.email,
        password_hash=get_password_hash(req.password),
        display_name=req.display_name or req.username,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token, summary="用户登录，返回 JWT access_token")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(models.User).where(models.User.username == form.username))
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="该账号已被禁用")

    token = create_access_token(subject=user.id)
    return Token(access_token=token, token_type="bearer")


@router.get("/me", response_model=UserOut, summary="获取当前登录用户信息")
def read_me(current_user: models.User = Depends(get_current_user)):
    return current_user