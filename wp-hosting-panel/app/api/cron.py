"""
Cron Jobs API
Scheduled task management
"""

import subprocess
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional, List

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.schemas import CronJobCreate, CronJobResponse, CronJobUpdate
from app.models.cronjob import CronJob
from app.models.user import User

router = APIRouter()


@router.post("/", response_model=CronJobResponse, status_code=status.HTTP_201_CREATED)
def create_cron(
    cron_data: CronJobCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new cron job"""
    # Validate cron expression
    if not _validate_cron(cron_data.schedule):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid cron expression",
        )

    # Create cron job record
    cron = CronJob(
        name=cron_data.name,
        command=cron_data.command,
        schedule=cron_data.schedule,
        description=cron_data.description,
        site_id=cron_data.site_id,
        owner_id=current_user.id,
    )

    db.add(cron)
    db.commit()
    db.refresh(cron)

    # Add to system crontab
    _add_to_crontab(cron)

    return cron


@router.get("/", response_model=List[CronJobResponse])
def list_crons(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all cron jobs"""
    return (
        db.query(CronJob)
        .filter(
            CronJob.owner_id == current_user.id,
        )
        .all()
    )


@router.get("/{cron_id}", response_model=CronJobResponse)
def get_cron(
    cron_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get cron job by ID"""
    cron = (
        db.query(CronJob)
        .filter(
            CronJob.id == cron_id,
            CronJob.owner_id == current_user.id,
        )
        .first()
    )

    if not cron:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cron job not found",
        )

    return cron


@router.put("/{cron_id}", response_model=CronJobResponse)
def update_cron(
    cron_id: int,
    cron_data: CronJobUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update cron job"""
    cron = (
        db.query(CronJob)
        .filter(
            CronJob.id == cron_id,
            CronJob.owner_id == current_user.id,
        )
        .first()
    )

    if not cron:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cron job not found",
        )

    # Update fields
    if cron_data.name is not None:
        cron.name = cron_data.name
    if cron_data.command is not None:
        cron.command = cron_data.command
    if cron_data.schedule is not None:
        if not _validate_cron(cron_data.schedule):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid cron expression",
            )
        cron.schedule = cron_data.schedule
    if cron_data.description is not None:
        cron.description = cron_data.description
    if cron_data.is_active is not None:
        cron.is_active = cron_data.is_active

    db.commit()
    db.refresh(cron)

    # Update crontab
    _update_crontab(cron)

    return cron


@router.delete("/{cron_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cron(
    cron_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete cron job"""
    cron = (
        db.query(CronJob)
        .filter(
            CronJob.id == cron_id,
            CronJob.owner_id == current_user.id,
        )
        .first()
    )

    if not cron:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cron job not found",
        )

    # Remove from crontab
    _remove_from_crontab(cron)

    # Delete record
    db.delete(cron)
    db.commit()

    return None


@router.post("/{cron_id}/run")
def run_cron(
    cron_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Run cron job immediately"""
    cron = (
        db.query(CronJob)
        .filter(
            CronJob.id == cron_id,
            CronJob.owner_id == current_user.id,
        )
        .first()
    )

    if not cron:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cron job not found",
        )

    # Run the command
    try:
        result = subprocess.run(
            cron.command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=300,
        )

        # Update last run time
        cron.last_run = datetime.utcnow()
        db.commit()

        return {
            "status": "success",
            "output": result.stdout,
            "error": result.stderr,
            "return_code": result.returncode,
        }

    except subprocess.TimeoutExpired:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Command timed out",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Command failed: {str(e)}",
        )


def _validate_cron(expression: str) -> bool:
    """Validate cron expression"""
    import re

    pattern = r"^(\d+|\*)(\s+(\d+|\*)){4}$"
    return bool(re.match(pattern, expression))


def _get_crontab_content(user: str) -> str:
    """Get current crontab content"""
    try:
        result = subprocess.run(
            ["crontab", "-l", "-u", user],
            capture_output=True,
            text=True,
        )
        return result.stdout if result.returncode == 0 else ""
    except Exception:
        return ""


def _add_to_crontab(cron: CronJob):
    """Add cron job to system crontab"""
    # Get existing crontab
    current = _get_crontab_content(f"user{cron.owner_id}")

    # Add new entry
    entry = f"{cron.schedule} {cron.command} # {cron.name}\n"

    # Write new crontab
    new_content = current + entry

    subprocess.run(
        ["crontab", "-", "-u", f"user{cron.owner_id}"],
        input=new_content,
        text=True,
        check=True,
    )


def _update_crontab(cron: CronJob):
    """Update cron job in system crontab"""
    # Remove first
    _remove_from_crontab(cron)

    # Then add
    if cron.is_active:
        _add_to_crontab(cron)


def _remove_from_crontab(cron: CronJob):
    """Remove cron job from system crontab"""
    current = _get_crontab_content(f"user{cron.owner_id}")

    # Remove entry by name
    lines = current.split("\n")
    new_lines = [line for line in lines if f"# {cron.name}" not in line]

    new_content = "\n".join(new_lines)

    if new_content.strip():
        subprocess.run(
            ["crontab", "-", "-u", f"user{cron.owner_id}"],
            input=new_content,
            text=True,
            check=True,
        )
    else:
        subprocess.run(
            ["crontab", "-r", "-u", f"user{cron.owner_id}"],
            check=False,
        )
