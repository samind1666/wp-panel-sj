"""
Files API
File manager for WordPress sites
"""

import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.site import Site
from app.models.user import User

router = APIRouter()


@router.get("/browse/{site_id}")
def browse_files(
    site_id: int,
    path: str = "",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Browse files in site directory"""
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

    # Security: prevent directory traversal
    site_path = Path(site.site_path).resolve()
    requested_path = (site_path / path).resolve()

    if not str(requested_path).startswith(str(site_path)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    if not requested_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Path not found",
        )

    # List directory contents
    items = []
    for item in requested_path.iterdir():
        items.append(
            {
                "name": item.name,
                "path": str(item.relative_to(site_path)),
                "type": "directory" if item.is_dir() else "file",
                "size": item.stat().st_size if item.is_file() else 0,
                "modified": datetime.fromtimestamp(item.stat().st_mtime).isoformat(),
            }
        )

    # Sort: directories first, then by name
    items.sort(key=lambda x: (x["type"] != "directory", x["name"].lower()))

    return {
        "path": str(requested_path.relative_to(site_path)),
        "parent": str(requested_path.parent.relative_to(site_path))
        if requested_path != site_path
        else None,
        "items": items,
    }


@router.get("/read/{site_id}")
def read_file(
    site_id: int,
    path: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Read file content"""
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

    site_path = Path(site.site_path).resolve()
    file_path = (site_path / path).resolve()

    if not str(file_path).startswith(str(site_path)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )

    # Check file size
    if file_path.stat().st_size > 1024 * 1024:  # 1MB limit
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File too large",
        )

    # Read content
    content = file_path.read_text(encoding="utf-8", errors="replace")

    return {
        "name": file_path.name,
        "path": str(file_path.relative_to(site_path)),
        "content": content,
        "size": file_path.stat().st_size,
        "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
    }


@router.post("/write/{site_id}")
def write_file(
    site_id: int,
    path: str,
    content: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Write file content"""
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

    site_path = Path(site.site_path).resolve()
    file_path = (site_path / path).resolve()

    if not str(file_path).startswith(str(site_path)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    # Security: only allow certain extensions
    allowed_extensions = [
        ".php",
        ".txt",
        ".html",
        ".css",
        ".js",
        ".json",
        ".md",
        ".yaml",
        ".yml",
    ]
    if file_path.suffix not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="File type not allowed",
        )

    # Write content
    file_path.write_text(content, encoding="utf-8")

    return {"status": "success"}


@router.post("/upload/{site_id}")
async def upload_file(
    site_id: int,
    path: str,
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload file to site"""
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

    site_path = Path(site.site_path).resolve()
    upload_path = (site_path / path / file.filename).resolve()

    if not str(upload_path).startswith(str(site_path)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    # Check extension
    ext = upload_path.suffix.lower().lstrip(".")
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="File type not allowed",
        )

    # Save file
    content = await file.read()

    with open(upload_path, "wb") as f:
        f.write(content)

    return {"status": "success", "filename": file.filename}


@router.delete("/delete/{site_id}")
def delete_file(
    site_id: int,
    path: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete file or directory"""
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

    site_path = Path(site.site_path).resolve()
    target_path = (site_path / path).resolve()

    if not str(target_path).startswith(str(site_path)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    if not target_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Path not found",
        )

    # Delete
    if target_path.is_dir():
        shutil.rmtree(target_path)
    else:
        target_path.unlink()

    return {"status": "success"}


@router.post("/create/{site_id}")
def create_directory(
    site_id: int,
    path: str,
    name: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create directory"""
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

    site_path = Path(site.site_path).resolve()
    new_dir = (site_path / path / name).resolve()

    if not str(new_dir).startswith(str(site_path)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    new_dir.mkdir(parents=True, exist_ok=True)

    return {"status": "success", "path": str(new_dir.relative_to(site_path))}
