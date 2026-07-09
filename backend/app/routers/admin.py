from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app import schemas, crud, auth, models
from typing import List
from app.config import settings

router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(current_user: models.User = Depends(auth.get_current_user)) -> models.User:
    """Guard: only users with role='admin' may access admin endpoints."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


# ---------- Users ----------

@router.get("/users", response_model=List[schemas.UserStats])
def list_users(
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    """List all users with their contribution stats."""
    users = crud.get_all_users(db)
    result = []
    for u in users:
        ecg_count = len(u.ecgs)
        annotation_count = sum(len(e.annotations) for e in u.ecgs)
        completed_count = sum(1 for e in u.ecgs if e.status == "Completed")
        result.append(schemas.UserStats(
            id=u.id,
            email=u.email,
            name=u.name,
            role=u.role,
            ecg_count=ecg_count,
            annotation_count=annotation_count,
            completed_count=completed_count,
        ))
    return result


@router.post("/users", response_model=schemas.UserResponse, status_code=201)
def create_user(
    user_in: schemas.AdminUserCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    """Create a new user and generate an invite link."""
    existing = crud.get_user_by_email(db, user_in.email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    from app.auth import create_access_token
    from datetime import timedelta
    import uuid
    
    # Create the user with a dummy password
    db_user = models.User(
        email=user_in.email,
        name=user_in.name,
        hashed_password="!",
        role=user_in.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    # Generate an invite token valid for 48 hours
    invite_token = create_access_token(
        data={"sub": db_user.email, "user_id": db_user.id, "type": "invite"},
        expires_delta=timedelta(hours=48)
    )
    invite_link = f"{settings.FRONTEND_URL}/register?token={invite_token}"
    
    # Try to send email
    from app.email import send_invite_email
    email_sent = send_invite_email(db_user.email, db_user.name, invite_token)
    
    if not email_sent:
        print(f"\n{'='*50}\n[DEBUG] INVITATION LINK FOR {db_user.email}:\n{invite_link}\n{'='*50}\n")

    return db_user


@router.put("/users/{user_id}", response_model=schemas.UserResponse)
def update_user(
    user_id: str,
    patch: schemas.AdminUserUpdate,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(require_admin),
):
    """Update user info or role."""
    db_user = crud.update_user(db, user_id, patch)
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user


@router.delete("/users/{user_id}", status_code=204)
def delete_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(require_admin),
):
    """Delete a user (cannot delete yourself)."""
    if user_id == current_admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    success = crud.delete_user(db, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    return None


# ---------- Stats ----------

@router.get("/stats", response_model=schemas.PlatformStats)
def get_platform_stats(
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    """Platform-wide aggregated statistics."""
    stats = crud.get_platform_stats(db)
    return schemas.PlatformStats(**stats)


# ---------- Timeline ----------

@router.get("/ecg-timeline", response_model=List[schemas.TimelineEntry])
def get_ecg_timeline(
    days: int = 30,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    """ECGs uploaded per day for the last N days."""
    return crud.get_ecg_timeline(db, days=days)


# ---------- Contributions ----------

@router.get("/contributions", response_model=List[schemas.ContributionEntry])
def get_user_contributions(
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    """Per-user ECG upload and annotation contribution counts."""
    return crud.get_user_contributions(db)
