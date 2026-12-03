"""
Configuration management for the SIH26009 backend.
Environment variables and feature flags.
"""
import os
from typing import Optional

# Feature flags
USE_SYNTHETIC: bool = os.getenv("USE_SYNTHETIC", "true").lower() == "true"
ENABLE_GEE: bool = os.getenv("ENABLE_GEE", "false").lower() == "true"

# Database
DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "postgresql://moil:moil@localhost:5432/sih26009"
)

# Redis
REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# API
API_V1_PREFIX: str = "/api/v1"
SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

# Google Earth Engine
GEE_PROJECT: Optional[str] = os.getenv("GEE_PROJECT", None)
GEE_SERVICE_ACCOUNT: Optional[str] = os.getenv("GEE_SERVICE_ACCOUNT", None)

# Application
DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
