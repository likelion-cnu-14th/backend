"""
Posts Router — 게시글 CRUD API

게시글 목록/상세는 누구나 가능.
작성/수정/삭제/좋아요는 JWT 인증 필요.

Phase 2+4: user_id 쿼리 파라미터 → Depends(get_current_user)로 변경
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.post import PostCreate, PostUpdate, PostResponse
from app.services import post_service
from app.repositories import like_repo
from app.models.like import Like

router = APIRouter(prefix="/posts", tags=["Posts"])


@router.get("/", response_model=list[PostResponse])
def get_posts(db: Session = Depends(get_db)):
    """
    게시글 전체 목록

    GET /posts
    로그인 불필요
    """
    return post_service.get_posts(db)


@router.get("/{post_id}", response_model=PostResponse)
def get_post(post_id: int, db: Session = Depends(get_db)):
    """
    게시글 상세 조회 (조회수 +1)

    GET /posts/3
    로그인 불필요
    """
    try:
        return post_service.get_post(db, post_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/", response_model=PostResponse)
def create_post(
    request: PostCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    게시글 작성

    POST /posts
    Authorization: Bearer {token}  ← 토큰에서 user_id 자동 추출
    """
    return post_service.create_post(db, current_user.id, request)


@router.patch("/{post_id}", response_model=PostResponse)
def update_post(
    post_id: int,
    request: PostUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    게시글 수정

    PATCH /posts/3
    Authorization: Bearer {token}
    요청: {"title": "새 제목"} (바꿀 필드만)
    """
    try:
        return post_service.update_post(db, current_user.id, post_id, request)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


@router.delete("/{post_id}")
def delete_post(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    게시글 삭제

    DELETE /posts/3
    Authorization: Bearer {token}
    """
    try:
        post_service.delete_post(db, current_user.id, post_id)
        return {"message": "게시글이 삭제되었습니다"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


# ── 좋아요 ──

@router.post("/{post_id}/like")
def toggle_like(
    post_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    좋아요 토글

    POST /posts/3/like
    Authorization: Bearer {token}
    """
    existing = like_repo.get_like(db, current_user.id, post_id)
    if existing:
        like_repo.delete_like(db, existing)
        message = "좋아요를 취소했습니다"
    else:
        new_like = Like(user_id=current_user.id, post_id=post_id)
        like_repo.create_like(db, new_like)
        message = "좋아요를 눌렀습니다"

    count = like_repo.get_like_count(db, post_id)
    return {"message": message, "like_count": count}
