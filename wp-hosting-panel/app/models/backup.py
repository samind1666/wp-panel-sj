"""
Backup Model
Database backups for WordPress sites
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Backup(Base):
    """Backup model"""

    __tablename__ = "backups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    size: Mapped[int] = mapped_column(Integer, default=0)  # bytes
    backup_type: Mapped[str] = mapped_column(
        String(50), default="full"
    )  # full, database, files
    status: Mapped[str] = mapped_column(
        String(50), default="completed"
    )  # pending, completed, failed
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Foreign keys
    site_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sites.id"), nullable=False
    )

    # Relationships
    site = relationship("Site", back_populates="backups")

    def __repr__(self):
        return f"<Backup {self.name}>"
