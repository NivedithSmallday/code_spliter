"""Application settings and configuration"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import ConfigDict


class Settings(BaseSettings):
    """Application configuration"""
    
    model_config = ConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore"
    )
    
    # GitHub
    github_token: str = os.getenv("GITHUB_TOKEN", "")
    github_webhook_secret: str = os.getenv("GITHUB_WEBHOOK_SECRET", "")
    
    # Server
    server_host: str = os.getenv("SERVER_HOST", "0.0.0.0")
    server_port: int = int(os.getenv("SERVER_PORT", "8000"))
    server_url: str = os.getenv("SERVER_URL", "http://localhost:8000")
    
    # Thresholds
    pr_file_threshold: int = 15
    
    # Paths
    temp_dir: Path = Path(os.getenv("TEMP_DIR", "/tmp/pr-splitter"))


settings = Settings()