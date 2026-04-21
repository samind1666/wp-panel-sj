"""
Pydantic Schemas
Request/Response validation schemas
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, ConfigDict


# User schemas
class UserBase(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    password: Optional[str] = Field(None, min_length=6)


class UserResponse(UserBase):
    id: int
    is_active: bool
    role: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Auth schemas
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# Site schemas
class SiteBase(BaseModel):
    domain: str
    site_title: str


class SiteCreate(SiteBase):
    admin_username: str = Field(..., min_length=3, max_length=100)
    admin_password: str = Field(..., min_length=8)
    admin_email: EmailStr
    php_version: str = "8.2"
    is_autobackup: bool = True
    backup_frequency: str = "daily"


class SiteUpdate(BaseModel):
    site_title: Optional[str] = None
    php_version: Optional[str] = None
    status: Optional[str] = None
    is_autobackup: Optional[bool] = None
    backup_frequency: Optional[str] = None


class SiteResponse(SiteBase):
    id: int
    site_path: str
    php_version: str
    status: str
    ssl_enabled: bool
    ssl_expiry: Optional[datetime]
    is_autobackup: bool
    backup_frequency: str
    created_at: datetime
    owner_id: int

    model_config = ConfigDict(from_attributes=True)


# Database schemas
class DatabaseBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)


class DatabaseCreate(DatabaseBase):
    site_id: Optional[int] = None


class DatabaseResponse(DatabaseBase):
    id: int
    username: str
    host: str
    created_at: int

    model_config = ConfigDict(from_attributes=True)


# CronJob schemas
class CronJobBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    command: str = Field(..., min_length=1)
    schedule: str = Field(
        ..., pattern=r"^[\d*\,/]+ [\d*\,/]+ [\d*\,/]+ [\d*\,/]+ [\d*\,/]+$"
    )


class CronJobCreate(CronJobBase):
    site_id: Optional[int] = None
    description: Optional[str] = None


class CronJobUpdate(BaseModel):
    name: Optional[str] = None
    command: Optional[str] = None
    schedule: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class CronJobResponse(CronJobBase):
    id: int
    description: Optional[str]
    is_active: bool
    last_run: Optional[datetime]
    next_run: Optional[datetime]
    created_at: datetime
    owner_id: int

    model_config = ConfigDict(from_attributes=True)


# Backup schemas
class BackupResponse(BaseModel):
    id: int
    name: str
    file_path: str
    size: int
    backup_type: str
    status: str
    created_at: datetime
    site_id: int

    model_config = ConfigDict(from_attributes=True)


# Dashboard schemas
class DashboardStats(BaseModel):
    total_sites: int
    active_sites: int
    total_domains: int
    ssl_enabled: int
    ssl_expiring_soon: int
    total_databases: int
    total_backups: int
    server_usage: dict
    recent_activity: list
