from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
        hide_input_in_errors=True,
    )
    access_mode: Literal["demo", "private"] = "demo"
    live_pages_per_day: int = Field(default=30, ge=0, le=10000)
    extraction_revision: str = Field(default="", max_length=128)
    tenant_requests_per_day: int = Field(default=120, ge=0, le=100000)
    live_requests_per_day: int | None = Field(default=None, ge=0, le=100000)
    planning_iterations: int = Field(default=8, ge=1, le=8)
    planning_calls: int = Field(default=25, ge=5, le=25)
    tenant_concurrency: int = Field(default=2, ge=1, le=32)
    v2_layout: bool = True
    planner_mode: Literal["off", "shadow", "active"] = "active"
    fee_adjustments: bool = True
    v2_shadow: bool = False
    v2_workspace: str = Field(default="", pattern=r"^(?:[a-f0-9]{32})?$")
    v2_admissions: bool = False
    stage_timings: bool = True
    shared_http_limits: bool = False
    require_worker_ready: bool = False
    demo: bool = True
    pilot_account_workspace: str = ""
    pilot_account_password_digests: dict[
        Literal["analyst", "borrower", "reviewer"], SecretStr
    ] = Field(default_factory=dict)
    mode: Literal["replay", "live"] = "replay"
    connector: Literal["sandbox"] = "sandbox"
    database_url: str = Field(
        default="sqlite:///.data/local.db", pattern=r"^(sqlite|postgresql\+psycopg)://"
    )
    origin: str = Field(default="http://localhost:3000", pattern=r"^https?://[\w.:-]+$")
    bucket: str = "evidra"
    s3_endpoint: Literal["", "http://store:9000", "https://t3.storageapi.dev"] = ""
    s3_user: str = ""
    s3_password: SecretStr = SecretStr("")
    sarvam_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("SARVAM_API_KEY", "SARVAM_KEY"),
    )

    def model_post_init(self, context):
        from urllib.parse import urlsplit

        if self.v2_admissions and not self.v2_workspace:
            raise ValueError("V2 admissions require an explicit workspace")
        origin = urlsplit(self.origin)
        if origin.hostname not in ("localhost", "127.0.0.1") and (
            self.access_mode != "private" or origin.scheme != "https"
        ):
            raise ValueError(
                "Remote deployments require private access and an HTTPS origin"
            )
        if (
            origin.hostname not in ("localhost", "127.0.0.1")
            and self.mode == "live"
            and (
                self.live_requests_per_day is None
                or not self.database_url.startswith("postgresql")
            )
        ):
            raise ValueError("Hosted live mode requires PostgreSQL and a request limit")
        if origin.hostname not in ("localhost", "127.0.0.1") and (
            not self.shared_http_limits
            or not self.database_url.startswith("postgresql")
        ):
            raise ValueError("Remote workspaces require shared PostgreSQL HTTP limits")
        if not self.demo:
            raise ValueError("Only demo deployments supported")
        if self.mode == "live" and not self.sarvam_key.get_secret_value().strip():
            raise ValueError("Missing Sarvam key")
        if origin.hostname not in ("localhost", "127.0.0.1") and not self.s3_endpoint:
            raise ValueError("Remote workspaces require persistent object storage")
        if self.s3_endpoint and not (
            self.s3_user and self.s3_password.get_secret_value()
        ):
            raise ValueError("Missing local store credentials")


cfg = Settings()
Path(".data").mkdir(exist_ok=True, mode=0o700)
