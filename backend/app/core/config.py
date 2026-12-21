"""Application settings, loaded from environment variables (prefix CNS_) or .env.

Required settings have no default, so the app refuses to start without them.
Secrets (gateway key, SMTP password) are never hard-coded.
"""
from ipaddress import ip_network

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CNS_", env_file=".env", extra="ignore")

    database_url: str                      # required
    lab_subnets: str                       # required, comma-separated CIDRs

    kill_switch_file: str = "/tmp/campusnet.killswitch"

    gateway_url: str | None = None
    gateway_api_key: SecretStr | None = None
    gateway_api_secret: SecretStr | None = None

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_sender: str = "campusnet@lab.local"
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    staff_recipients: str = ""             # comma-separated emails

    breaker_failure_threshold: int = 3

    auth_secret: SecretStr | None = None
    auth_ttl_seconds: int = 3600
    cors_origins: str = "http://localhost:5173"

    @field_validator("lab_subnets")
    @classmethod
    def _valid_subnets(cls, v: str) -> str:
        parts = [p.strip() for p in v.split(",") if p.strip()]
        if not parts:
            raise ValueError("at least one lab subnet is required")
        for p in parts:
            ip_network(p)  # raises ValueError if invalid
        return ",".join(parts)

    @property
    def lab_networks(self):
        return [ip_network(p) for p in self.lab_subnets.split(",")]

    @property
    def staff_list(self) -> list[str]:
        return [e.strip() for e in self.staff_recipients.split(",") if e.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [e.strip() for e in self.cors_origins.split(",") if e.strip()]


def get_settings() -> Settings:
    return Settings()
