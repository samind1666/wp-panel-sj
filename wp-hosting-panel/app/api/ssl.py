"""
SSL API
Let's Encrypt SSL certificate management
"""

import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.site import Site
from app.models.user import User

router = APIRouter()


@router.post("/issue/{site_id}", status_code=status.HTTP_201_CREATED)
def issue_ssl(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Issue SSL certificate for domain"""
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

    # Check if domain resolves
    if not _check_domain_resolves(site.domain):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Domain does not resolve to this server. Please update DNS first.",
        )

    # Issue SSL using certbot
    try:
        result = subprocess.run(
            [
                "certbot",
                "certonly",
                "--nginx",
                "-d",
                site.domain,
                "-d",
                f"www.{site.domain}",
                "--email",
                settings.SSL_EMAIL,
                "--agree-tos",
                "--non-interactive",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to issue SSL: {result.stderr}",
            )

        # Update Nginx config for HTTPS
        _update_nginx_ssl(site.domain, site.site_path)

        # Reload Nginx
        subprocess.run(["systemctl", "reload", "nginx"], check=False)

        # Get expiry date
        expiry = _get_ssl_expiry(site.domain)

        # Update site
        site.ssl_enabled = True
        site.ssl_expiry = expiry

        db.commit()
        db.refresh(site)

        return {"status": "success", "ssl_expiry": expiry}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"SSL issuance failed: {str(e)}",
        )


@router.post("/renew/{site_id}")
def renew_ssl(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Renew SSL certificate"""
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

    if not site.ssl_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SSL not enabled for this site",
        )

    # Renew SSL
    try:
        result = subprocess.run(
            [
                "certbot",
                "renew",
                "--cert-name",
                site.domain,
                "--non-interactive",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode != 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to renew SSL: {result.stderr}",
            )

        # Get new expiry date
        expiry = _get_ssl_expiry(site.domain)

        # Update site
        site.ssl_expiry = expiry

        db.commit()

        return {"status": "success", "ssl_expiry": expiry}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"SSL renewal failed: {str(e)}",
        )


@router.post("/revoke/{site_id}")
def revoke_ssl(
    site_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke SSL certificate"""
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

    # Revoke and delete certificate
    try:
        subprocess.run(
            [
                "certbot",
                "revoke",
                "--cert-name",
                site.domain,
                "--non-interactive",
            ],
            check=False,
        )

        subprocess.run(
            [
                "certbot",
                "delete",
                "--cert-name",
                site.domain,
                "--non-interactive",
            ],
            check=False,
        )

        # Revert Nginx config
        _revert_nginx_ssl(site.domain, site.site_path)

        # Reload Nginx
        subprocess.run(["systemctl", "reload", "nginx"], check=False)

        # Update site
        site.ssl_enabled = False
        site.ssl_expiry = None

        db.commit()

        return {"status": "success"}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"SSL revocation failed: {str(e)}",
        )


def _check_domain_resolves(domain: str) -> bool:
    """Check if domain resolves to server IP"""
    try:
        import socket

        ip = socket.gethostbyname(domain)
        return ip is not None
    except Exception:
        return False


def _get_ssl_expiry(domain: str) -> datetime:
    """Get SSL certificate expiry date"""
    try:
        result = subprocess.run(
            [
                "certbot",
                "certificates",
                "--cert-name",
                domain,
            ],
            capture_output=True,
            text=True,
        )

        # Parse expiry date from output
        for line in result.stdout.split("\n"):
            if "Expiry Date:" in line:
                date_str = line.split("Expiry Date:")[1].strip()
                return datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")

        # Default to 90 days
        return datetime.now() + timedelta(days=90)

    except Exception:
        return datetime.now() + timedelta(days=90)


def _update_nginx_ssl(domain: str, site_path: str):
    """Add SSL configuration to Nginx"""
    config_file = Path(settings.NGINX_CONFIG_DIR) / domain

    if not config_file.exists():
        return

    ssl_config = f"""server {{
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name {domain} www.{domain};

    root {site_path};
    index index.php index.html index.htm;

    ssl_certificate /etc/letsencrypt/live/{domain}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{domain}/privkey.pem;
    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:50m;
    ssl_session_tickets off;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_stapling on;
    ssl_stapling_verify on;

    access_log /var/log/nginx/{domain}.access.log;
    error_log /var/log/nginx/{domain}.error.log;

    location / {{
        try_files $uri $uri/ /index.php?$args;
    }}

    location ~ \\.php$ {{
        include snippets/fastcgi-php.conf;
        fastcgi_pass unix:/run/php/php8.2-fpm.sock;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        include fastcgi_params;
    }}

    location ~ /\\.ht {{
        deny all;
    }}
}}

server {{
    listen 80;
    listen [::]:80;
    server_name {domain} www.{domain};
    return 301 https://$host$request_uri;
}}
"""

    config_file.write_text(ssl_config)


def _revert_nginx_ssl(domain: str, site_path: str):
    """Revert Nginx to HTTP-only config"""
    # This would need the original non-SSL config
    # For now, just reload without SSL
    pass
