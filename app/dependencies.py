"""
dependencies.py — 공용 의존성

Router 계층에서 Depends()로 가져다 쓰는 공용 함수 모음.
특정 계층에 속하지 않는 "횡단 관심사(Cross-cutting concern)"를 담당한다.

get_current_user:
  - 요청 헤더의 JWT 토큰을 검증하고
  - 토큰에서 user_id를 꺼내
  - DB에서 User 객체를 찾아 반환한다
  - 토큰이 없거나 위조된 경우 → 401 Unauthorized
"""

import os

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.repositories import user_repo

load_dotenv()
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "changeme")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

# OAuth2PasswordBearer:
# - 요청 헤더의 "Authorization: Bearer {token}" 에서 토큰을 자동으로 꺼낸다
# - tokenUrl: Swagger UI의 [Authorize] 버튼이 토큰을 받아올 엔드포인트
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    JWT 토큰을 검증하고 현재 유저를 반환한다.

    사용법 (Router에서):
        @router.post("/posts")
        def create_post(current_user: User = Depends(get_current_user)):
            # current_user.id, current_user.role 바로 사용 가능
            ...

    흐름:
    1. oauth2_scheme이 헤더에서 토큰 추출
    2. jwt.decode()로 서명 검증 + 페이로드 추출
    3. 페이로드에서 user_id 꺼내기
    4. DB에서 User 조회
    5. User 반환 → Router 함수의 파라미터로 주입

    실패 케이스:
    - 토큰 없음 → 401 (oauth2_scheme이 처리)
    - 토큰 위조/만료 → 401 (JWTError)
    - 탈퇴한 유저 → 401
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="인증 정보가 올바르지 않습니다",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = user_repo.get_user_by_id(db, user_id)
    if user is None:
        raise credentials_exception

    return user
