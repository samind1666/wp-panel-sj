"""
Sites API
WordPress site management endpoints
"""

import os
import subprocess
import secrets
import string
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import Optional, List
import os

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.schemas import SiteResponse, SiteUpdate
from app.models.site import Site
from app.models.user import User
from app.services.wordpress import WordPressInstaller
from app.services.database import DatabaseManager

router = APIRouter()


@router.post("/test")
def create_site_test(
    data: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Simple test endpoint - creates site record only"""
    domain = data.get("domain", "test.local")
    site_title = data.get("site_title", domain)
    php_version = data.get("php_version", "8.2")

    import platform

    if platform.system() == "Windows":
        web_root = r"D:\web panel sj python\wp-panel"
    else:
        web_root = "/var/www"

    site_path = os.path.join(web_root, domain)

    try:
        os.makedirs(site_path, exist_ok=True)
    except:
        pass

    site = Site(
        domain=domain,
        site_title=site_title,
        site_path=site_path,
        admin_username="admin",
        admin_email="admin@localhost",
        php_version=php_version,
        owner_id=current_user.id,
        status="pending",
        is_autobackup=True,
        backup_frequency="daily",
    )

    db.add(site)
    db.commit()
    db.refresh(site)

    return JSONResponse(
        {
            "id": site.id,
            "domain": site.domain,
            "site_title": site.site_title,
            "php_version": site.php_version,
            "status": site.status,
        }
    )

    import platform

    if platform.system() == "Windows":
        web_root = r"D:\web panel sj python\wp-panel"
    else:
        web_root = "/var/www"

    site_path = os.path.join(web_root, domain)

    site = Site(
        domain=domain,
        site_title=site_title,
        site_path=site_path,
        admin_username="admin",
        admin_email="admin@localhost",
        php_version=php_version,
        owner_id=current_user.id,
        status="pending",
        is_autobackup=True,
        backup_frequency="daily",
    )

    db.add(site)
    db.commit()
    db.refresh(site)

    return site


@router.post("/create")
def create_site(
    domain: str,
    site_title: str = None,
    admin_username: str = "admin",
    admin_password: str = "admin123",
    admin_email: str = "admin@localhost",
    php_version: str = "7.4",
    db: Session = Depends(get_db),
):
    """Create a new WordPress site - actual deployment"""
    import platform

    if platform.system() == "Windows":
        web_root = r"D:\web panel sj python\wp-panel"
    else:
        web_root = "/var/www/wpsj-sites"

    site_path = os.path.join(web_root, domain)
    db_name = f"wp_{domain.replace('.', '')}"
    db_user = db_name
    db_password = "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(12)
    )

    try:
        os.makedirs(site_path, exist_ok=True)
    except:
        pass

    # Create database using shell script
    db_script = f"""
#!/bin/bash
mysql -u root -e "CREATE DATABASE IF NOT EXISTS {db_name};"
mysql -u root -e "DROP USER IF EXISTS '{db_user}'@'localhost';"
mysql -u root -e "CREATE USER '{db_user}'@'localhost' IDENTIFIED BY '{db_password}';"
mysql -u root -e "GRANT ALL PRIVILEGES ON {db_name}.* TO '{db_user}'@'localhost';"
mysql -u root -e "FLUSH PRIVILEGES;"
"""
    try:
        result = subprocess.run(
            ["bash", "-c", db_script], capture_output=True, text=True, timeout=15
        )
        print(f"DB create result: {result.returncode}")
        if result.stderr:
            print(f"DB stderr: {result.stderr}")
    except Exception as e:
        print(f"DB creation error: {e}")
    except Exception as e:
        print(f"Database creation error: {e}")

    try:
        installer = WordPressInstaller(
            domain=domain,
            site_path=site_path,
            admin_username=admin_username,
            admin_password=admin_password,
            admin_email=admin_email,
            db_name=db_name,
            db_user=db_user,
            db_password=db_password,
            php_version=php_version,
        )
        installer.install()
        installer.create_nginx_config()
        print(f"WordPress installed successfully for {domain}")
    except Exception as e:
        print(f"WordPress installation error for {domain}: {e}")
        import traceback

        traceback.print_exc()

    site = Site(
        domain=domain,
        site_title=site_title or domain,
        site_path=site_path,
        admin_username=admin_username,
        admin_email=admin_email,
        php_version=php_version,
        owner_id=1,
        status="active",
        is_autobackup=True,
        backup_frequency="daily",
    )

    db.add(site)
    db.commit()
    db.refresh(site)

    return {"status": "success", "domain": domain, "site_path": site_path}


@router.get("/all", response_model=List[SiteResponse])
def list_all_sites(db: Session = Depends(get_db)):
    """List all sites - for demo"""
    sites = db.query(Site).all()
    return sites


@router.get("/", response_model=List[SiteResponse])
def list_sites(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all sites for current user"""
    sites = db.query(Site).filter(Site.owner_id == current_user.id).all()
    return sites


@router.get("/{site_id}", response_model=SiteResponse)
def get_site(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get site by ID"""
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

    return site


@router.put("/{site_id}", response_model=SiteResponse)
def update_site(
    site_id: int,
    site_data: SiteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update site settings"""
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

    # Update fields
    if site_data.site_title is not None:
        site.site_title = site_data.site_title
    if site_data.php_version is not None:
        site.php_version = site_data.php_version
    if site_data.status is not None:
        site.status = site_data.status
    if site_data.is_autobackup is not None:
        site.is_autobackup = site_data.is_autobackup
    if site_data.backup_frequency is not None:
        site.backup_frequency = site_data.backup_frequency

    db.commit()
    db.refresh(site)

    return site


@router.delete("/{site_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_site(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a WordPress site (requires authentication)"""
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

    # Delete files
    subprocess.run(["rm", "-rf", site.site_path], shell=True)

    # Delete Nginx config
    nginx_config_file = Path(settings.NGINX_CONFIG_DIR) / site.domain
    nginx_enabled_file = Path(settings.NGINX_ENABLED_DIR) / site.domain
    nginx_config_file.unlink(missing_ok=True)
    nginx_enabled_file.unlink(missing_ok=True)

    # Delete database (if associated)
    if site.database_id:
        try:
            db_manager = DatabaseManager(db)
            db_manager.delete_database(site.database_id)
        except Exception as e:
            print(f"Database deletion error: {e}")

    # Delete site record
    db.delete(site)
    db.commit()

    return None
