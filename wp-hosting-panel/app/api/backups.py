"""
Backups API
Automatic backup management
"""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.backup import Backup
from app.models.site import Site
from app.models.user import User

router = APIRouter()


@router.post("/create/{site_id}", status_code=status.HTTP_201_CREATED)
def create_backup(
    site_id: int,
    backup_type: str = "full",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new backup"""
    site = (
        db.query(Site)
        .filter(
            Site.id == site_id,
            Site.owner_id == current_user.id,
        )
        .first()
    )

    if not site:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Site not found",
        )

    # Create backup directory
    backup_dir = Path(settings.BACKUP_DIR) / site.domain
    backup_dir.mkdir(parents=True, exist_ok=True)

    # Generate backup filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"backup_{backup_type}_{timestamp}.tar.gz"
    backup_path = backup_dir / backup_name

    try:
        # Create archive
        if backup_type in ["full", "files"]:
            subprocess.run(
                [
                    "tar",
                    "-czf",
                    str(backup_path),
                    "-C",
                    str(Path(site.site_path).parent),
                    site.domain,
                ],
                check=True,
                capture_output=True,
            )

        if backup_type in ["full", "database"]:
            # Dump database
            if site.database_id:
                db_dump = backup_dir / f"db_{timestamp}.sql"
                subprocess.run(
                    [
                        "mysqldump",
                        "-u",
                        "root",
                        site.database.name,
                    ],
                    stdout=open(db_dump, "w"),
                    check=True,
                )

                # Compress database dump
                subprocess.run(
                    [
                        "gzip",
                        str(db_dump),
                    ],
                    check=True,
                )

        # Get size
        size = backup_path.stat().st_size if backup_path.exists() else 0

        # Create backup record
        backup = Backup(
            name=backup_name,
            file_path=str(backup_path),
            size=size,
            backup_type=backup_type,
            status="completed",
            site_id=site_id,
        )

        db.add(backup)
        db.commit()
        db.refresh(backup)

        return backup

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Backup failed: {str(e)}",
        )


@router.get("/list/{site_id}")
def list_backups(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all backups for site"""
    site = (
        db.query(Site)
        .filter(
            Site.id == site_id,
            Site.owner_id == current_user.id,
        )
        .first()
    )

    if not site:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Site not found",
        )

    return (
        db.query(Backup)
        .filter(Backup.site_id == site_id)
        .order_by(Backup.created_at.desc())
        .all()
    )


@router.get("/download/{backup_id}")
def download_backup(
    backup_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download backup file"""
    backup = (
        db.query(Backup)
        .join(Site)
        .filter(
            Backup.id == backup_id,
            Site.owner_id == current_user.id,
        )
        .first()
    )

    if not backup:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backup not found",
        )

    backup_path = Path(backup.file_path)

    if not backup_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backup file not found",
        )

    from fastapi.responses import FileResponse

    return FileResponse(
        path=str(backup_path),
        filename=backup.name,
        media_type="application/gzip",
    )


@router.delete("/{backup_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_backup(
    backup_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete backup"""
    backup = (
        db.query(Backup)
        .join(Site)
        .filter(
            Backup.id == backup_id,
            Site.owner_id == current_user.id,
        )
        .first()
    )

    if not backup:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backup not found",
        )

    # Delete file
    backup_path = Path(backup.file_path)
    if backup_path.exists():
        backup_path.unlink()

    # Delete record
    db.delete(backup)
    db.commit()

    return None


@router.post("/restore/{backup_id}")
def restore_backup(
    backup_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Restore from backup"""
    backup = (
        db.query(Backup)
        .join(Site)
        .filter(
            Backup.id == backup_id,
            Site.owner_id == current_user.id,
        )
        .first()
    )

    if not backup:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backup not found",
        )

    backup_path = Path(backup.file_path)
    site = backup.site

    if not backup_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Backup file not found",
        )

    try:
        # Extract archive
        subprocess.run(
            [
                "tar",
                "-xzf",
                str(backup_path),
                "-C",
                str(Path(site.site_path).parent),
            ],
            check=True,
            capture_output=True,
        )

        # Set permissions
        subprocess.run(
            [
                "chown",
                "-R",
                "www-data:www-data",
                site.site_path,
            ],
            check=True,
        )

        return {"status": "success"}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Restore failed: {str(e)}",
        )


def create_autobackup(site_id: int):
    """Automatic backup task (called by scheduler)"""
    # This would be called by Celery or Cron
    pass
