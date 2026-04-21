"""
Core Configuration Module
Load and manage application settings
"""

import os
from functools import lru_cache
from typing import List, Optional

import yaml
from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""

    # App settings
    APP_NAME: str = "WP Hosting Panel"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    SECRET_KEY: str = "change-me-in-production"
    JWT_SECRET: str = "jwt-secret-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Database
    DB_TYPE: str = "sqlite"
    DB_URL: str = "sqlite:///./wp_panel.db"
    DB_HOST: Optional[str] = None
    DB_PORT: int = 3306
    DB_NAME: str = "wp_panel"
    DB_USER: Optional[str] = None
    DB_PASSWORD: Optional[str] = None

    # Server
    WEB_ROOT: str = "/var/www"
    NGINX_CONFIG_DIR: str = "/etc/nginx/sites-available"
    NGINX_ENABLED_DIR: str = "/etc/nginx/sites-enabled"
    PHP_SOCKET: str = "/run/php/php-fpm.sock"
    PHP_VERSION: str = "8.2"
    BACKUP_DIR: str = "/backups"
    LOG_DIR: str = "/var/log/wp-panel"

    # WordPress
    WP_DOWNLOAD_URL: str = "https://wordpress.org/latest.tar.gz"
    WP_CLI_PATH: str = "/usr/local/bin/wp"

    # MySQL
    MYSQL_ROOT_PASSWORD: Optional[str] = None
    RENEWAL_DAYS: int = 30

    # Security
    RATE_LIMIT_PER_MINUTE: int = 60
    CORS_ORIGINS: List[str] = ["*"]
    ALLOWED_EXTENSIONS: List[str] = [
        "jpg",
        "jpeg",
        "png",
        "gif",
        "pdf",
        "zip",
        "tar",
        "gz",
    ]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    @field_validator("ALLOWED_EXTENSIONS", mode="before")
    @classmethod
    def parse_allowed_extensions(cls, v):
        if isinstance(v, str):
            return [ext.strip() for ext in v.split(",")]
        return v


class AppConfig:
    """Configuration loader from YAML file"""

    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        self._config = {}
        self._load_config()

    def _load_config(self):
        """Load configuration from YAML file"""
        if os.path.exists(self.config_path):
            with open(self.config_path, "r") as f:
                # Replace environment variables
                content = f.read()
                for key, value in os.environ.items():
                    placeholder = f"${{{key}}}"
                    if placeholder in content:
                        content = content.replace(placeholder, value)

                self._config = yaml.safe_load(content)

    def get(self, key: str, default=None):
        """Get configuration value"""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default
        return value


@lru_cache()
def get_settings() -> Settings:
    """Get application settings (cached)"""
    return Settings()


# Global settings instance
settings = get_settings()
