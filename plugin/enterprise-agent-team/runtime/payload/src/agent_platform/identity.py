from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from .domain import (
    ActorPrincipal,
    ActorSubjectType,
    AuthenticationMode,
    IdentityAuditEvent,
    IdentitySession,
    IdentitySessionStatus,
    MachineSessionIssueRequest,
    OperatingMode,
    SessionRevokeRequest,
    SessionTokenResponse,
    SoloSessionIssueRequest,
    new_id,
    utc_now,
)
from .errors import AuthenticationError, NotFoundError, PolicyViolationError
from .settings import Settings
from .store import InMemoryStore


Clock = Callable[[], datetime]


def _base64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _base64url_decode(value: str) -> bytes:
    try:
        padding = "=" * (-len(value) % 4)
        return base64.b64decode(
            value + padding,
            altchars=b"-_",
            validate=True,
        )
    except (ValueError, UnicodeEncodeError) as error:
        raise AuthenticationError("session token encoding is invalid") from error


class IdentityService:
    """Trusted actor resolution for development headers and signed solo sessions."""

    _TOKEN_FIELDS = {
        "version",
        "session_id",
        "tenant_id",
        "actor_id",
        "subject_type",
        "roles",
        "issued_at",
        "authenticated_at",
        "expires_at",
    }

    def __init__(
        self,
        settings: Settings,
        store: InMemoryStore,
        *,
        clock: Clock = utc_now,
    ) -> None:
        self._settings = settings
        self._store = store
        self._clock = clock

    @property
    def authentication_mode(self) -> AuthenticationMode:
        return self._settings.authentication_mode

    @property
    def operating_mode(self) -> OperatingMode:
        return self._settings.operating_mode

    def authenticate(
        self,
        tenant_id: str,
        *,
        authorization: str | None,
        development_actor_id: str | None,
    ) -> ActorPrincipal:
        now = self._now()
        if self.authentication_mode == AuthenticationMode.DEVELOPMENT_HEADERS:
            if development_actor_id is None or len(development_actor_id.strip()) < 3:
                raise AuthenticationError("X-Actor-ID is required in development mode")
            actor_id = development_actor_id.strip()
            return ActorPrincipal(
                actor_id=actor_id,
                tenant_id=tenant_id,
                subject_type=ActorSubjectType.HUMAN,
                roles=("development-actor",),
                auth_method="development_header",
                issued_at=now,
                authenticated_at=now,
            )
        token = self._extract_bearer_token(authorization)
        claims = self._decode_and_verify(token)
        if claims["tenant_id"] != tenant_id:
            raise AuthenticationError("session token tenant does not match X-Tenant-ID")
        try:
            session = self._store.get_identity_session(tenant_id, claims["session_id"])
        except NotFoundError as error:
            raise AuthenticationError("session is not active") from error
        self._validate_session(token, claims, session, now)
        return session.principal()

    def issue_solo_session(
        self,
        request: SoloSessionIssueRequest,
        bootstrap_secret: str | None,
    ) -> SessionTokenResponse:
        if self.authentication_mode != AuthenticationMode.SIGNED_SESSIONS:
            raise PolicyViolationError("signed session authentication is not enabled")
        if self.operating_mode != OperatingMode.SOLO_OPERATOR:
            raise PolicyViolationError("solo session is only available in solo_operator mode")
        expected = self._required_secret("solo_bootstrap_secret")
        if bootstrap_secret is None or not hmac.compare_digest(
            bootstrap_secret.encode("utf-8"),
            expected,
        ):
            raise AuthenticationError("solo bootstrap authentication failed")
        return self._issue_session(
            tenant_id=self._settings.solo_tenant_id,
            actor_id=self._settings.solo_owner_actor_id,
            subject_type=ActorSubjectType.HUMAN,
            roles=("owner", "release-approver", "reconciliation-operator"),
            auth_method="solo_bootstrap",
            ttl_seconds=self._settings.human_session_ttl_seconds,
            issuer_actor_id=self._settings.solo_owner_actor_id,
            reason=request.purpose,
        )

    def issue_machine_session(
        self,
        tenant_id: str,
        request: MachineSessionIssueRequest,
        issuer: ActorPrincipal,
    ) -> SessionTokenResponse:
        self.require_human_authority(
            issuer,
            tenant_id,
            action="identity.issue_machine_session",
            step_up=True,
        )
        roles = tuple(role.strip() for role in request.roles)
        allowed_roles = {
            ActorSubjectType.AGENT: {"agent-runtime", "read-only-observer"},
            ActorSubjectType.SERVICE: {
                "worker",
                "publisher",
                "read-only-observer",
            },
        }[request.subject_type]
        unsupported = sorted(set(roles) - allowed_roles)
        if unsupported:
            raise PolicyViolationError(
                f"machine session requested unsupported roles: {unsupported}"
            )
        return self._issue_session(
            tenant_id=tenant_id,
            actor_id=request.actor_id.strip(),
            subject_type=request.subject_type,
            roles=roles,
            auth_method="owner_delegation",
            ttl_seconds=request.ttl_seconds,
            issuer_actor_id=issuer.actor_id,
            reason=request.purpose,
        )

    def revoke_session(
        self,
        tenant_id: str,
        session_id: str,
        request: SessionRevokeRequest,
        issuer: ActorPrincipal,
    ) -> IdentitySession:
        self.require_human_authority(
            issuer,
            tenant_id,
            action="identity.revoke_session",
            step_up=True,
        )
        current = self._store.get_identity_session(tenant_id, session_id)
        if current.status == IdentitySessionStatus.REVOKED:
            return current
        now = self._now()
        updated = current.model_copy(
            update={
                "status": IdentitySessionStatus.REVOKED,
                "version": current.version + 1,
                "revoked_at": now,
                "revoked_by": issuer.actor_id,
                "revocation_reason": request.reason,
            }
        )
        saved, _ = self._store.save_identity_session_with_event(
            updated,
            expected_version=current.version,
            issuer_actor_id=issuer.actor_id,
            reason=request.reason,
        )
        return saved

    def events(self, tenant_id: str) -> tuple[IdentityAuditEvent, ...]:
        return self._store.list_identity_events(tenant_id)

    def require_human_authority(
        self,
        principal: ActorPrincipal,
        tenant_id: str,
        *,
        action: str,
        step_up: bool,
    ) -> None:
        if principal.tenant_id != tenant_id:
            raise PolicyViolationError(f"actor tenant cannot authorize {action}")
        if principal.subject_type != ActorSubjectType.HUMAN:
            raise PolicyViolationError(f"human authority is required for {action}")
        if self.authentication_mode == AuthenticationMode.DEVELOPMENT_HEADERS:
            return
        if self.operating_mode == OperatingMode.SOLO_OPERATOR:
            if principal.actor_id != self._settings.solo_owner_actor_id:
                raise PolicyViolationError(f"solo Owner authority is required for {action}")
            if "owner" not in principal.roles:
                raise PolicyViolationError(f"owner role is required for {action}")
        if step_up:
            age = (self._now() - principal.authenticated_at).total_seconds()
            if age < 0 or age > self._settings.step_up_max_age_seconds:
                raise PolicyViolationError(
                    f"recent Owner authentication is required for {action}"
                )

    @staticmethod
    def authorize_request(
        principal: ActorPrincipal,
        method: str,
        path: str,
    ) -> None:
        if principal.subject_type == ActorSubjectType.HUMAN:
            return
        roles = set(principal.roles)
        if path == "/v1/auth/me":
            return
        if "read-only-observer" in roles and method == "GET":
            if path != "/v1/auth/events":
                return
        if "worker" in roles:
            worker_paths = {
                "/v1/work-items/claim",
                "/v1/workers/run-once",
            }
            if method == "POST" and (
                path in worker_paths
                or path.endswith("/heartbeat")
                or path.endswith("/complete")
                or path.endswith("/fail")
            ):
                return
            if method == "GET" and path.startswith("/v1/work-items/"):
                return
        if "publisher" in roles and method == "POST":
            if path == "/v1/outbox/claim" or (
                path.startswith("/v1/outbox/") and path.endswith("/ack")
            ):
                return
        if "agent-runtime" in roles:
            allowed_prefixes = (
                "/v1/artifact-bundles",
                "/v1/sandbox-runs",
                "/v1/build-runs",
                "/v1/test-runs",
                "/v1/harness-runs",
                "/v1/graph-runs",
                "/v1/lifecycle-runs",
                "/v1/memories",
                "/v1/memory-reflections",
                "/v1/memory-metrics",
                "/v1/model-invocations",
                "/v1/optimization-candidates",
                "/v1/optimization-deployments",
                "/v1/optimization-cycles",
                "/v1/optimization-observations",
                "/v1/releases",
                "/v1/release-targets",
            )
            if path.startswith(allowed_prefixes):
                return
        raise PolicyViolationError(
            f"machine identity is not authorized for {method} {path}"
        )

    def _issue_session(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        subject_type: ActorSubjectType,
        roles: tuple[str, ...],
        auth_method: str,
        ttl_seconds: int,
        issuer_actor_id: str,
        reason: str,
    ) -> SessionTokenResponse:
        now = self._now()
        expires_at = now + timedelta(seconds=ttl_seconds)
        session_id = new_id("session")
        claims = {
            "version": 1,
            "session_id": session_id,
            "tenant_id": tenant_id,
            "actor_id": actor_id,
            "subject_type": subject_type.value,
            "roles": list(roles),
            "issued_at": int(now.timestamp()),
            "authenticated_at": int(now.timestamp()),
            "expires_at": int(expires_at.timestamp()),
        }
        token = self._encode_and_sign(claims)
        token_sha256 = hashlib.sha256(token.encode("utf-8")).hexdigest()
        session = IdentitySession(
            id=session_id,
            tenant_id=tenant_id,
            actor_id=actor_id,
            subject_type=subject_type,
            roles=roles,
            auth_method=auth_method,
            token_sha256=token_sha256,
            issued_at=now,
            authenticated_at=now,
            expires_at=expires_at,
        )
        saved, _ = self._store.add_identity_session_with_event(
            session,
            issuer_actor_id=issuer_actor_id,
            reason=reason,
        )
        return SessionTokenResponse(
            access_token=token,
            session_id=saved.id,
            expires_at=saved.expires_at,
            principal=saved.principal(),
        )

    def _encode_and_sign(self, claims: dict[str, Any]) -> str:
        payload = json.dumps(
            claims,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        ).encode("utf-8")
        encoded = _base64url_encode(payload)
        signature = hmac.new(
            self._required_secret("session_signing_secret"),
            encoded.encode("ascii"),
            hashlib.sha256,
        ).digest()
        return f"{encoded}.{_base64url_encode(signature)}"

    def _decode_and_verify(self, token: str) -> dict[str, Any]:
        try:
            encoded, provided_signature = token.split(".")
        except ValueError as error:
            raise AuthenticationError("session token structure is invalid") from error
        expected_signature = hmac.new(
            self._required_secret("session_signing_secret"),
            encoded.encode("ascii"),
            hashlib.sha256,
        ).digest()
        signature = _base64url_decode(provided_signature)
        if not hmac.compare_digest(signature, expected_signature):
            raise AuthenticationError("session token signature is invalid")
        try:
            claims = json.loads(_base64url_decode(encoded))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise AuthenticationError("session token payload is invalid") from error
        if not isinstance(claims, dict) or set(claims) != self._TOKEN_FIELDS:
            raise AuthenticationError("session token claims are invalid")
        try:
            normalized = {
                **claims,
                "version": int(claims["version"]),
                "roles": tuple(str(role) for role in claims["roles"]),
                "issued_at": int(claims["issued_at"]),
                "authenticated_at": int(claims["authenticated_at"]),
                "expires_at": int(claims["expires_at"]),
            }
            ActorSubjectType(str(normalized["subject_type"]))
        except (TypeError, ValueError) as error:
            raise AuthenticationError("session token claim types are invalid") from error
        if normalized["version"] != 1:
            raise AuthenticationError("session token version is unsupported")
        return normalized

    @staticmethod
    def _extract_bearer_token(authorization: str | None) -> str:
        if authorization is None:
            raise AuthenticationError("Authorization Bearer token is required")
        scheme, separator, token = authorization.partition(" ")
        if separator != " " or scheme.lower() != "bearer" or not token.strip():
            raise AuthenticationError("Authorization must use a Bearer token")
        return token.strip()

    @staticmethod
    def _claims_datetime(timestamp: int) -> datetime:
        try:
            return datetime.fromtimestamp(timestamp, timezone.utc)
        except (OverflowError, OSError, ValueError) as error:
            raise AuthenticationError("session token timestamp is invalid") from error

    def _validate_session(
        self,
        token: str,
        claims: dict[str, Any],
        session: IdentitySession,
        now: datetime,
    ) -> None:
        if session.status != IdentitySessionStatus.ACTIVE:
            raise AuthenticationError("session has been revoked")
        token_sha256 = hashlib.sha256(token.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(token_sha256, session.token_sha256):
            raise AuthenticationError("session token does not match durable session")
        expected = (
            session.id,
            session.tenant_id,
            session.actor_id,
            session.subject_type.value,
            session.roles,
            int(session.issued_at.timestamp()),
            int(session.authenticated_at.timestamp()),
            int(session.expires_at.timestamp()),
        )
        received = (
            claims["session_id"],
            claims["tenant_id"],
            claims["actor_id"],
            claims["subject_type"],
            claims["roles"],
            claims["issued_at"],
            claims["authenticated_at"],
            claims["expires_at"],
        )
        if expected != received:
            raise AuthenticationError("session token claims do not match durable session")
        expires_at = self._claims_datetime(claims["expires_at"])
        if now >= expires_at:
            raise AuthenticationError("session token has expired")

    def _required_secret(self, field_name: str) -> bytes:
        secret = getattr(self._settings, field_name)
        if secret is None:
            raise PolicyViolationError(f"{field_name} is not configured")
        return secret.get_secret_value().encode("utf-8")

    def _now(self) -> datetime:
        now = self._clock()
        if now.tzinfo is None:
            raise RuntimeError("identity clock must return a timezone-aware datetime")
        return now.astimezone(timezone.utc)
