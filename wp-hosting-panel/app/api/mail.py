"""
Mail Server API
Email mailbox management endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import secrets
import hashlib

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.mailbox import Mailbox

router = APIRouter()


def hash_password(password: str) -> str:
    """Hash password for mail server (Dovecot format)"""
    return hashlib.sha256(password.encode()).hexdigest()


@router.get("/all")
def list_all_mailboxes(db: Session = Depends(get_db)):
    """List all mailboxes"""
    mailboxes = db.query(Mailbox).all()
    return [
        {
            "id": m.id,
            "email": m.email,
            "domain": m.domain,
            "quota_mb": m.quota_mb,
            "is_active": m.is_active,
            "owner_id": m.owner_id,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in mailboxes
    ]


@router.post("/")
def create_mailbox(
    data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new mailbox"""
    email = data.get("email", "").strip().lower()
    password = data.get("password", secrets.token_hex(8))
    quota_mb = data.get("quota_mb", 100)

    if not email or "@" not in email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valid email address required",
        )

    domain = email.split("@")[1]

    existing = db.query(Mailbox).filter(Mailbox.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already exists",
        )

    mailbox = Mailbox(
        email=email,
        password=hash_password(password),
        domain=domain,
        quota_mb=quota_mb,
        owner_id=current_user.id,
        is_active=True,
    )
    db.add(mailbox)
    db.commit()
    db.refresh(mailbox)

    return {
        "id": mailbox.id,
        "email": mailbox.email,
        "domain": mailbox.domain,
        "quota_mb": mailbox.quota_mb,
        "is_active": mailbox.is_active,
        "owner_id": mailbox.owner_id,
    }


@router.get("/")
def list_mailboxes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List user's mailboxes"""
    mailboxes = db.query(Mailbox).filter(Mailbox.owner_id == current_user.id).all()
    return [
        {
            "id": m.id,
            "email": m.email,
            "domain": m.domain,
            "quota_mb": m.quota_mb,
            "is_active": m.is_active,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in mailboxes
    ]


@router.get("/{mailbox_id}")
def get_mailbox(
    mailbox_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get mailbox by ID"""
    mailbox = (
        db.query(Mailbox)
        .filter(
            Mailbox.id == mailbox_id,
            Mailbox.owner_id == current_user.id,
        )
        .first()
    )

    if not mailbox:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mailbox not found",
        )

    return {
        "id": mailbox.id,
        "email": mailbox.email,
        "domain": mailbox.domain,
        "quota_mb": mailbox.quota_mb,
        "is_active": mailbox.is_active,
        "owner_id": mailbox.owner_id,
    }


@router.delete("/{mailbox_id}")
def delete_mailbox(
    mailbox_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a mailbox"""
    mailbox = (
        db.query(Mailbox)
        .filter(
            Mailbox.id == mailbox_id,
            Mailbox.owner_id == current_user.id,
        )
        .first()
    )

    if not mailbox:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mailbox not found",
        )

    db.delete(mailbox)
    db.commit()

    return {"message": "Mailbox deleted successfully"}


@router.post("/{mailbox_id}/rotate-password")
def rotate_password(
    mailbox_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Rotate mailbox password"""
    mailbox = (
        db.query(Mailbox)
        .filter(
            Mailbox.id == mailbox_id,
            Mailbox.owner_id == current_user.id,
        )
        .first()
    )

    if not mailbox:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mailbox not found",
        )

    new_password = secrets.token_hex(8)
    mailbox.password = hash_password(new_password)
    db.commit()

    return {"password": new_password}
