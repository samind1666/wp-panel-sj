"""
Site Model
Database model for WordPress sites
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Site(Base):
    """WordPress site model"""

    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    domain: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    site_title: Mapped[str] = mapped_column(String(255), nullable=False)
    site_path: Mapped[str] = mapped_column(String(500), nullable=False)
    admin_username: Mapped[str] = mapped_column(String(100), nullable=False)
    admin_email: Mapped[str] = mapped_column(String(255), nullable=False)
    php_version: Mapped[str] = mapped_column(String(10), default="8.2")
    status: Mapped[str] = mapped_column(
        String(50), default="active"
    )  # active, suspended, pending
    ssl_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    ssl_expiry: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    is_autobackup: Mapped[bool] = mapped_column(Boolean, default=True)
    backup_frequency: Mapped[str] = mapped_column(String(50), default="daily")
    nginx_config: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Foreign keys
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False
    )
    database_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("databases.id"), nullable=True
    )

    # Relationships
    owner = relationship("User", back_populates="sites")
    database = relationship("Database", back_populates="site", uselist=False)
    backups = relationship(
        "Backup", back_populates="site", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Site {self.domain}>"
