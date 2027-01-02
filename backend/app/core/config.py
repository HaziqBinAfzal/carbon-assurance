from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "Carbon Assurance"
    app_version: str = "0.1.0"
    environment: str = "development"
    database_url: str


settings = Settings()
