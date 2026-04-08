"""
Auth Service — 회원가입/로그인 비즈니스 로직

Phase 2+4 변경사항:
- 비밀번호: 평문 → bcrypt 해싱
- 로그인 응답: user_id → JWT 토큰
"""

import os
from datetime import datetime, timedelta, timezone

import bcrypt
from dotenv import load_dotenv
from jose import jwt
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories import user_repo
from app.schemas.auth import LoginRequest, SignupRequest

load_dotenv()
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "changeme")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))


def _hash_password(plain: str) -> str:
    """비밀번호를 bcrypt로 해싱한다."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(plain: str, hashed: str) -> bool:
    """평문과 해시가 일치하는지 검증한다."""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def signup(db: Session, request: SignupRequest):
    """
    회원가입

    1. 이메일 중복 체크
    2. 비밀번호를 bcrypt로 해싱 (평문은 저장하지 않음)
    3. DB에 저장

    bcrypt 특성:
    - 단방향: 해시 → 원문 복원 불가
    - 같은 비밀번호도 매번 다른 해시값 (salt 자동 추가)
    - DB 탈취당해도 비밀번호 노출 안 됨
    """
    existing = user_repo.get_user_by_email(db, request.email)
    if existing:
        raise ValueError("이미 존재하는 이메일입니다")

    hashed_pw = _hash_password(request.password)

    new_user = User(
        email=request.email,
        username=request.username,
        password=hashed_pw,
        nickname=request.nickname,
    )
    return user_repo.create_user(db, new_user)


def login(db: Session, request: LoginRequest):
    """
    로그인

    1. email로 유저 조회
    2. pwd_context.verify()로 비밀번호 검증
       - verify(평문, 해시) → True/False
       - 평문을 해싱해서 저장된 해시와 비교 (역방향 복원 아님)
    3. JWT 토큰 발급

    JWT 페이로드:
    - sub: user_id (subject — 이 토큰이 누구것인지)
    - role: 역할 (user / admin)
    - exp: 만료 시각 (UTC 기준)
    """
    user = user_repo.get_user_by_email(db, request.email)

    if not user or not _verify_password(request.password, user.password):
        raise ValueError("이메일 또는 비밀번호가 올바르지 않습니다")

    expire = datetime.now(timezone.utc) + timedelta(minutes=EXPIRE_MINUTES)
    payload = {
        "sub": user.id,
        "role": user.role,
        "exp": expire,
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    return {"access_token": token, "token_type": "bearer", "nickname": user.nickname}
