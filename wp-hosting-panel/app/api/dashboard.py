"""
Dashboard API
Statistics and overview endpoints
"""

import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.schemas import DashboardStats
from app.models.backup import Backup
from app.models.cronjob import CronJob
from app.models.database import Database
from app.models.site import Site
from app.models.user import User

router = APIRouter()


@router.get("/", response_model=DashboardStats)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get dashboard statistics"""
    # Site statistics
    total_sites = db.query(Site).filter(Site.owner_id == current_user.id).count()
    active_sites = (
        db.query(Site)
        .filter(
            Site.owner_id == current_user.id,
            Site.status == "active",
        )
        .count()
    )

    # Domain statistics
    total_domains = total_sites
    ssl_enabled = (
        db.query(Site)
        .filter(
            Site.owner_id == current_user.id,
            Site.ssl_enabled == True,
        )
        .count()
    )

    # SSL expiring soon (within 30 days)
    ssl_expiring_soon = (
        db.query(Site)
        .filter(
            Site.owner_id == current_user.id,
            Site.ssl_enabled == True,
            Site.ssl_expiry != None,
            Site.ssl_expiry <= datetime.now() + timedelta(days=settings.RENEWAL_DAYS),
        )
        .count()
    )

    # Database statistics
    total_databases = (
        db.query(Database)
        .filter(
            Database.owner_id == current_user.id,
        )
        .count()
    )

    # Backup statistics
    total_backups = (
        db.query(Backup)
        .join(Site)
        .filter(
            Site.owner_id == current_user.id,
        )
        .count()
    )

    # Server usage
    server_usage = _get_server_usage()

    # Recent activity
    recent_activity = _get_recent_activity(db, current_user.id)

    return DashboardStats(
        total_sites=total_sites,
        active_sites=active_sites,
        total_domains=total_domains,
        ssl_enabled=ssl_enabled,
        ssl_expiring_soon=ssl_expiring_soon,
        total_databases=total_databases,
        total_backups=total_backups,
        server_usage=server_usage,
        recent_activity=recent_activity,
    )


@router.get("/health")
def get_health_check(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get system health status"""
    health = {
        "nginx": _check_service("nginx"),
        "php-fpm": _check_service("php8.2-fpm"),
        "mysql": _check_service("mysql"),
        "disk": _get_disk_usage(),
        "memory": _get_memory_usage(),
        "cpu": _get_cpu_usage(),
    }

    return health


@router.get("/sites-health")
def get_sites_health(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get health status of all sites"""
    sites = db.query(Site).filter(Site.owner_id == current_user.id).all()

    sites_health = []
    for site in sites:
        status_code = _check_site_status(site.domain)
        sites_health.append(
            {
                "id": site.id,
                "domain": site.domain,
                "status": "online" if status_code == 200 else "offline",
                "status_code": status_code,
                "ssl_enabled": site.ssl_enabled,
            }
        )

    return sites_health


def _get_server_usage() -> dict:
    """Get server resource usage"""
    usage = {
        "cpu": 0,
        "memory": 0,
        "disk": 0,
    }

    try:
        # CPU usage
        result = subprocess.run(
            ["awk", "{print $1}", "/proc/loadavg"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            usage["cpu"] = float(result.stdout.strip())

        # Memory usage
        result = subprocess.run(
            [
                "free",
                "-m",
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            lines = result.stdout.split("\n")
            for line in lines:
                if "Mem:" in line:
                    parts = line.split()
                    total = int(parts[1])
                    used = int(parts[2])
                    usage["memory"] = round(used / total * 100, 2) if total > 0 else 0

        # Disk usage
        result = subprocess.run(
            [
                "df",
                "-h",
                "/",
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            lines = result.stdout.split("\n")
            for line in lines:
                if "/" in line:
                    parts = line.split()
                    usage["disk"] = int(parts[4].rstrip("%"))

    except Exception:
        pass

    return usage


def _get_recent_activity(db: Session, user_id: int) -> list:
    """Get recent activity"""
    activities = []

    # Recent sites
    recent_sites = (
        db.query(Site)
        .filter(
            Site.owner_id == user_id,
        )
        .order_by(Site.created_at.desc())
        .limit(5)
        .all()
    )

    for site in recent_sites:
        activities.append(
            {
                "type": "site_created",
                "description": f"Created site {site.domain}",
                "timestamp": site.created_at.isoformat(),
            }
        )

    # Recent backups
    recent_backups = (
        db.query(Backup)
        .join(Site)
        .filter(
            Site.owner_id == user_id,
        )
        .order_by(Backup.created_at.desc())
        .limit(5)
        .all()
    )

    for backup in recent_backups:
        activities.append(
            {
                "type": "backup_created",
                "description": f"Backup created for {backup.site.domain}",
                "timestamp": backup.created_at.isoformat(),
            }
        )

    # Sort by timestamp
    activities.sort(key=lambda x: x["timestamp"], reverse=True)

    return activities[:10]


def _check_service(service: str) -> bool:
    """Check if service is running"""
    try:
        result = subprocess.run(
            [
                "systemctl",
                "is-active",
                service,
            ],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0
    except Exception:
        return False


def _get_disk_usage() -> dict:
    """Get disk usage"""
    try:
        result = subprocess.run(
            [
                "df",
                "-h",
                "/",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            lines = result.stdout.split("\n")
            for line in lines:
                if "/" in line:
                    parts = line.split()
                    total = parts[1]
                    used = parts[2]
                    available = parts[3]
                    percent = parts[4]
                    return {
                        "total": total,
                        "used": used,
                        "available": available,
                        "percent": int(percent.rstrip("%")),
                    }
    except Exception:
        pass

    return {}


def _get_memory_usage() -> dict:
    """Get memory usage"""
    try:
        result = subprocess.run(
            [
                "free",
                "-h",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            lines = result.stdout.split("\n")
            for line in lines:
                if "Mem:" in line:
                    parts = line.split()
                    total = parts[1]
                    used = parts[2]
                    free = parts[3]
                    return {
                        "total": total,
                        "used": used,
                        "free": free,
                    }
    except Exception:
        pass

    return {}


def _get_cpu_usage() -> dict:
    """Get CPU usage"""
    try:
        result = subprocess.run(
            [
                "top",
                "-bn1",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            lines = result.stdout.split("\n")
            for line in lines:
                if "Cpu(s)" in line or "%Cpu" in line:
                    parts = line.split()
                    return {"raw": " ".join(parts[1:4])}
    except Exception:
        pass

    return {}


def _check_site_status(domain: str) -> int:
    """Check if site is responding"""
    try:
        result = subprocess.run(
            [
                "curl",
                "-o",
                "/dev/null",
                "-s",
                "-w",
                "%{http_code}",
                f"http://{domain}",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )

        if result.returncode == 0:
            return int(result.stdout.strip())
    except Exception:
        pass

    return 0
