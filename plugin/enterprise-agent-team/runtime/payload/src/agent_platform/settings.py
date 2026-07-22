from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .domain import AuthenticationMode, ModelExecutionMode, OperatingMode


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGENT_PLATFORM_", extra="ignore")

    app_name: str = "Enterprise Agent Platform"
    environment: str = "development"
    roles_registry_path: Path = PROJECT_ROOT / "registries" / "core-roles.yaml"
    lifecycle_registry_path: Path = PROJECT_ROOT / "registries" / "regulated-lifecycle.yaml"
    workflow_composition_registry_path: Path = (
        PROJECT_ROOT / "registries" / "workflow-compositions.yaml"
    )
    agent_definitions_path: Path = PROJECT_ROOT / "agent-definitions"
    agent_skills_path: Path = PROJECT_ROOT / "agent-skills"
    project_governance_path: Path = PROJECT_ROOT / "governance" / "project-governance.yaml"
    state_database_path: Path | None = None
    artifact_store_path: Path | None = None
    workspace_root_path: Path | None = None
    sandbox_root_path: Path | None = None
    deployment_root_path: Path | None = None
    deployment_execution_enabled: bool = True
    deployment_start_timeout_seconds: int = Field(default=15, ge=1, le=300)
    deployment_health_timeout_seconds: float = Field(default=1.0, ge=0.1, le=30)
    deployment_canary_health_checks: int = Field(default=3, ge=1, le=20)
    sandbox_exec_path: Path = Path("/usr/bin/sandbox-exec")
    sandbox_execution_enabled: bool = True
    sandbox_default_timeout_seconds: int = Field(default=120, ge=1, le=3600)
    sandbox_max_timeout_seconds: int = Field(default=600, ge=1, le=3600)
    sandbox_max_output_bytes: int = Field(
        default=1_000_000, ge=1024, le=10_000_000
    )
    sandbox_max_processes: int = Field(default=8, ge=1, le=64)
    sandbox_heartbeat_interval_seconds: float = Field(default=1.0, ge=0.1, le=30)
    sandbox_recovery_stale_seconds: int = Field(default=30, ge=5, le=3600)
    max_artifact_file_bytes: int = Field(default=1_000_000, ge=1, le=10_000_000)
    max_artifact_bundle_bytes: int = Field(default=10_000_000, ge=1, le=50_000_000)
    authentication_mode: AuthenticationMode = AuthenticationMode.DEVELOPMENT_HEADERS
    operating_mode: OperatingMode = OperatingMode.SOLO_OPERATOR
    model_execution_mode: ModelExecutionMode = ModelExecutionMode.DETERMINISTIC
    solo_owner_actor_id: str = Field(default="solo-owner", min_length=3, max_length=160)
    solo_tenant_id: str = Field(default="solo", min_length=2, max_length=120)
    session_signing_secret: SecretStr | None = None
    solo_bootstrap_secret: SecretStr | None = None
    human_session_ttl_seconds: int = Field(default=900, ge=60, le=86400)
    step_up_max_age_seconds: int = Field(default=300, ge=30, le=3600)

    @model_validator(mode="after")
    def validate_authentication_configuration(self) -> "Settings":
        if self.sandbox_default_timeout_seconds > self.sandbox_max_timeout_seconds:
            raise ValueError(
                "sandbox_default_timeout_seconds cannot exceed sandbox_max_timeout_seconds"
            )
        if self.authentication_mode != AuthenticationMode.SIGNED_SESSIONS:
            return self
        if self.operating_mode != OperatingMode.SOLO_OPERATOR:
            raise ValueError(
                "signed session bootstrap currently supports solo_operator mode only"
            )
        for field_name in ("session_signing_secret", "solo_bootstrap_secret"):
            secret = getattr(self, field_name)
            if secret is None or len(secret.get_secret_value().encode("utf-8")) < 32:
                raise ValueError(f"{field_name} must contain at least 32 UTF-8 bytes")
        return self
