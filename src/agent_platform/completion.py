from __future__ import annotations

import hashlib
import json
from typing import Any

from .artifacts import ArtifactService
from .domain import (
    AcceptanceDossierStatus,
    AcceptanceDomain,
    AcceptanceOutcome,
    ArtifactBundleCreate,
    ArtifactFileCreate,
    ArtifactKind,
    DefectSeverity,
    DefectStatus,
    FinalAcceptanceDecision,
    FinalAcceptanceDecisionType,
    FinalAcceptanceDossier,
    FinalAcceptanceDossierCreate,
    FinalAcceptanceEvent,
    FinalDistributionBundle,
    FinalDistributionCreate,
    FinalDistributionVerification,
    LifecycleRunStatus,
    ReleaseStatus,
    utc_now,
)
from .errors import ConflictError, InvalidTransitionError, NotFoundError, PolicyViolationError
from .project_isolation import assert_same_project
from .store import InMemoryStore


REQUIRED_HANDOVER_PATHS = frozenset(
    {
        "operations/slo.md",
        "operations/monitoring-and-alerting.md",
        "operations/incident-response.md",
        "operations/backup-and-recovery.md",
        "operations/support-model.md",
        "operations/upgrade-and-rollback.md",
        "operations/security-operations.md",
        "operations/data-operations.md",
    }
)


def _canonical_sha256(value: object) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _json_document(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
        default=str,
    ) + "\n"


class CompletionService:
    """Creates the evidence-bound final acceptance and distribution records."""

    def __init__(self, store: InMemoryStore, artifacts: ArtifactService) -> None:
        self._store = store
        self._artifacts = artifacts

    def create_dossier(
        self,
        tenant_id: str,
        request: FinalAcceptanceDossierCreate,
        actor_id: str,
    ) -> FinalAcceptanceDossier:
        release = self._store.get_release(tenant_id, request.release_id)
        if release.status != ReleaseStatus.RUNNING:
            raise InvalidTransitionError(
                f"final acceptance requires a running Release: {release.status}"
            )
        if release.health_checks_passed < 1 or release.health_url is None:
            raise PolicyViolationError("running Release has no health validation evidence")
        target = self._store.get_release_target(tenant_id, release.target_id)
        if target.active_release_id != release.id:
            raise PolicyViolationError("Release is not the active project target")

        lifecycle = self._store.get_lifecycle_run(tenant_id, request.lifecycle_run_id)
        if lifecycle.status != LifecycleRunStatus.OPERATIONAL:
            raise InvalidTransitionError(
                f"final acceptance requires an operational lifecycle: {lifecycle.status}"
            )
        assert_same_project(release.project_id, lifecycle.project_id)
        if lifecycle.task_id is not None and lifecycle.task_id != release.task_id:
            raise PolicyViolationError("lifecycle and Release belong to different Tasks")
        if (
            lifecycle.graph_run_id is not None
            and lifecycle.graph_run_id != release.graph_run_id
        ):
            raise PolicyViolationError("lifecycle and Release belong to different Graphs")

        source = self._artifacts.get(tenant_id, release.bundle_id)
        handover = self._artifacts.get(tenant_id, request.handover_bundle_id)
        assert_same_project(release.project_id, source.project_id, handover.project_id)
        if source.kind != ArtifactKind.SOURCE_BUNDLE:
            raise PolicyViolationError("Release source is not a source Bundle")
        if handover.kind != ArtifactKind.OPERATIONAL_HANDOVER:
            raise PolicyViolationError("handover evidence has the wrong artifact kind")
        if handover.task_id != release.task_id:
            raise PolicyViolationError("handover evidence belongs to a different Task")
        for bundle in (source, handover):
            verification = self._artifacts.verify(tenant_id, bundle.id)
            if not verification.valid:
                raise PolicyViolationError(
                    f"acceptance input Bundle failed verification: {bundle.id}"
                )
        handover_paths = {item.path for item in handover.files}
        missing_handover = sorted(REQUIRED_HANDOVER_PATHS - handover_paths)
        if missing_handover:
            raise PolicyViolationError(
                f"operational handover is incomplete: {missing_handover}"
            )

        results = {item.domain: item for item in request.domain_results}
        missing_domains = sorted(
            (domain.value for domain in set(AcceptanceDomain) - set(results))
        )
        extra_domains = sorted(
            domain.value for domain in set(results) - set(AcceptanceDomain)
        )
        if missing_domains or extra_domains:
            raise PolicyViolationError(
                "acceptance domain set is incomplete: "
                f"missing={missing_domains} extra={extra_domains}"
            )
        failed_domains = sorted(
            item.domain.value
            for item in request.domain_results
            if item.outcome == AcceptanceOutcome.FAILED
        )
        if failed_domains:
            raise PolicyViolationError(
                f"failed acceptance domains block completion: {failed_domains}"
            )
        blocking_defects = sorted(
            item.defect_id
            for item in request.defects
            if item.severity in {DefectSeverity.P0, DefectSeverity.P1}
            and item.status != DefectStatus.RESOLVED
        )
        if blocking_defects:
            raise PolicyViolationError(
                f"unresolved P0/P1 defects block completion: {blocking_defects}"
            )

        seed = {
            "schema_version": "1.0.0",
            "tenant_id": tenant_id,
            "project_id": release.project_id,
            "release_id": release.id,
            "release_manifest_sha256": release.manifest_sha256,
            "lifecycle_run_id": lifecycle.id,
            "source_bundle_id": source.id,
            "source_bundle_sha256": source.bundle_sha256,
            "handover_bundle_id": handover.id,
            "handover_bundle_sha256": handover.bundle_sha256,
            "domain_results": [
                item.model_dump(mode="json")
                for item in sorted(request.domain_results, key=lambda item: item.domain.value)
            ],
            "defects": [
                item.model_dump(mode="json")
                for item in sorted(request.defects, key=lambda item: item.defect_id)
            ],
            "target_validation_refs": sorted(request.target_validation_refs),
        }
        dossier_id = f"acceptance_{_canonical_sha256(seed)[:40]}"
        try:
            return self._store.get_acceptance_dossier(tenant_id, dossier_id)
        except NotFoundError:
            pass

        report_lines = [
            "# Final Acceptance Report",
            "",
            f"Release: `{release.id}`",
            f"Lifecycle: `{lifecycle.id}`",
            f"Source Bundle SHA-256: `{source.bundle_sha256}`",
            f"Operational handover SHA-256: `{handover.bundle_sha256}`",
            "",
            "## Acceptance Domains",
            "",
        ]
        for item in sorted(request.domain_results, key=lambda value: value.domain.value):
            report_lines.append(
                f"- {item.domain.value}: {item.outcome.value} - {item.summary}"
            )
        report_lines.extend(
            [
                "",
                "## Defects",
                "",
                (
                    "No recorded defects."
                    if not request.defects
                    else "Every P0/P1 defect is resolved; remaining items carry an owner, disposition, and due date."
                ),
                "",
                "Owner acceptance is recorded separately after the final distribution Bundle is verified.",
                "",
            ]
        )
        dossier_bundle = self._artifacts.create(
            tenant_id,
            ArtifactBundleCreate(
                task_id=release.task_id,
                run_id=None,
                kind=ArtifactKind.FINAL_ACCEPTANCE_DOSSIER,
                description="Evidence-bound final acceptance dossier",
                files=(
                    ArtifactFileCreate(
                        path="acceptance-dossier.json",
                        media_type="application/json",
                        content=_json_document({"dossier_id": dossier_id, **seed}),
                    ),
                    ArtifactFileCreate(
                        path="final-acceptance-report.md",
                        media_type="text/markdown",
                        content="\n".join(report_lines),
                    ),
                ),
            ),
            actor_id,
        )
        dossier = FinalAcceptanceDossier(
            id=dossier_id,
            tenant_id=tenant_id,
            project_id=release.project_id,
            task_id=release.task_id,
            lifecycle_run_id=lifecycle.id,
            release_id=release.id,
            release_manifest_sha256=release.manifest_sha256,
            source_bundle_id=source.id,
            source_bundle_sha256=source.bundle_sha256,
            handover_bundle_id=handover.id,
            handover_bundle_sha256=handover.bundle_sha256,
            dossier_bundle_id=dossier_bundle.id,
            dossier_bundle_sha256=dossier_bundle.bundle_sha256,
            domain_results=tuple(
                sorted(request.domain_results, key=lambda item: item.domain.value)
            ),
            defects=tuple(sorted(request.defects, key=lambda item: item.defect_id)),
            target_validation_refs=tuple(sorted(request.target_validation_refs)),
            created_by=actor_id,
        )
        saved, _ = self._store.add_acceptance_dossier_with_event(
            dossier,
            event_type="acceptance.dossier_ready",
            actor_id=actor_id,
            payload={
                "dossier_bundle_id": dossier_bundle.id,
                "dossier_bundle_sha256": dossier_bundle.bundle_sha256,
                "release_id": release.id,
                "lifecycle_run_id": lifecycle.id,
            },
        )
        return saved

    def get_dossier(self, tenant_id: str, dossier_id: str) -> FinalAcceptanceDossier:
        return self._store.get_acceptance_dossier(tenant_id, dossier_id)

    def list_dossiers(self, tenant_id: str) -> tuple[FinalAcceptanceDossier, ...]:
        return self._store.list_acceptance_dossiers(tenant_id)

    def dossier_events(
        self, tenant_id: str, dossier_id: str
    ) -> tuple[FinalAcceptanceEvent, ...]:
        return self._store.list_acceptance_events(tenant_id, dossier_id)

    def create_distribution(
        self,
        tenant_id: str,
        request: FinalDistributionCreate,
        actor_id: str,
    ) -> FinalDistributionBundle:
        dossier = self.get_dossier(tenant_id, request.dossier_id)
        if dossier.status not in {
            AcceptanceDossierStatus.READY_FOR_DISTRIBUTION,
            AcceptanceDossierStatus.WAITING_OWNER_ACCEPTANCE,
        }:
            raise InvalidTransitionError(
                f"final distribution cannot be created from {dossier.status}"
            )
        release = self._store.get_release(tenant_id, dossier.release_id)
        source = self._artifacts.get(tenant_id, dossier.source_bundle_id)
        handover = self._artifacts.get(tenant_id, dossier.handover_bundle_id)
        dossier_bundle = self._artifacts.get(tenant_id, dossier.dossier_bundle_id)
        assert_same_project(
            dossier.project_id,
            release.project_id,
            source.project_id,
            handover.project_id,
            dossier_bundle.project_id,
        )
        self._require_distribution_source_files(source)
        for bundle in (source, handover, dossier_bundle):
            verification = self._artifacts.verify(tenant_id, bundle.id)
            if not verification.valid:
                raise PolicyViolationError(
                    f"final distribution input failed verification: {bundle.id}"
                )

        manifest = {
            "schema_version": "1.0.0",
            "tenant_id": tenant_id,
            "project_id": dossier.project_id,
            "task_id": dossier.task_id,
            "distribution_version": request.distribution_version,
            "channel": request.channel.strip(),
            "recipient": request.recipient.strip(),
            "dossier_id": dossier.id,
            "dossier_bundle_id": dossier.dossier_bundle_id,
            "dossier_bundle_sha256": dossier.dossier_bundle_sha256,
            "release_id": release.id,
            "release_manifest_sha256": release.manifest_sha256,
            "source_bundle_id": source.id,
            "source_bundle_sha256": source.bundle_sha256,
            "build_run_id": release.build_run_id,
            "test_run_id": release.test_run_id,
            "test_evidence_sha256": release.test_evidence_sha256,
            "handover_bundle_id": handover.id,
            "handover_bundle_sha256": handover.bundle_sha256,
            "target_id": release.target_id,
            "health_url": release.health_url,
            "target_validation_refs": list(dossier.target_validation_refs),
        }
        manifest_sha256 = _canonical_sha256(manifest)
        distribution_id = f"distribution_{manifest_sha256[:40]}"
        try:
            existing = self._store.get_final_distribution(
                tenant_id, distribution_id
            )
        except NotFoundError:
            existing = None
        if existing is not None:
            self._bind_distribution_to_dossier(dossier, existing, actor_id)
            return existing

        files: list[ArtifactFileCreate] = [
            ArtifactFileCreate(
                path="distribution-manifest.json",
                media_type="application/json",
                content=_json_document(
                    {
                        "distribution_id": distribution_id,
                        "manifest_sha256": manifest_sha256,
                        **manifest,
                    }
                ),
            ),
            ArtifactFileCreate(
                path="README.md",
                media_type="text/markdown",
                content=(
                    "# Final Distribution\n\n"
                    f"Version: `{request.distribution_version}`\n\n"
                    f"Release: `{release.id}`\n\n"
                    "Verify `distribution-manifest.json` and all recorded SHA-256 values before installation or deployment.\n"
                ),
            ),
        ]
        files.extend(self._copy_bundle_files(tenant_id, source.id, "application"))
        files.extend(self._copy_bundle_files(tenant_id, handover.id, "handover"))
        files.extend(self._copy_bundle_files(tenant_id, dossier_bundle.id, "acceptance"))
        if len(files) > 100:
            raise PolicyViolationError(
                "final distribution exceeds the controlled 100-file Bundle limit"
            )
        artifact = self._artifacts.create(
            tenant_id,
            ArtifactBundleCreate(
                task_id=dossier.task_id,
                run_id=None,
                kind=ArtifactKind.FINAL_DISTRIBUTION,
                description=(
                    f"Final distribution {request.distribution_version} for "
                    f"{request.channel.strip()}"
                ),
                files=tuple(files),
            ),
            actor_id,
        )
        distribution = FinalDistributionBundle(
            id=distribution_id,
            tenant_id=tenant_id,
            project_id=dossier.project_id,
            task_id=dossier.task_id,
            dossier_id=dossier.id,
            release_id=release.id,
            distribution_version=request.distribution_version,
            channel=request.channel.strip(),
            recipient=request.recipient.strip(),
            artifact_bundle_id=artifact.id,
            artifact_bundle_sha256=artifact.bundle_sha256,
            manifest_sha256=manifest_sha256,
            created_by=actor_id,
        )
        saved = self._store.add_final_distribution(distribution)
        self._bind_distribution_to_dossier(dossier, saved, actor_id)
        return saved

    def get_distribution(
        self, tenant_id: str, distribution_id: str
    ) -> FinalDistributionBundle:
        return self._store.get_final_distribution(tenant_id, distribution_id)

    def list_distributions(
        self, tenant_id: str
    ) -> tuple[FinalDistributionBundle, ...]:
        return self._store.list_final_distributions(tenant_id)

    def verify_distribution(
        self, tenant_id: str, distribution_id: str
    ) -> FinalDistributionVerification:
        distribution = self.get_distribution(tenant_id, distribution_id)
        errors: list[str] = []
        checks: list[str] = []
        artifact = self._artifacts.get(tenant_id, distribution.artifact_bundle_id)
        if artifact.kind != ArtifactKind.FINAL_DISTRIBUTION:
            errors.append("artifact kind is not final_distribution")
        verification = self._artifacts.verify(tenant_id, artifact.id)
        if not verification.valid:
            errors.extend(verification.errors)
        elif artifact.bundle_sha256 != distribution.artifact_bundle_sha256:
            errors.append("distribution artifact hash changed")
        else:
            checks.append("distribution_artifact_verified")
        try:
            manifest_file = self._artifacts.read_file(
                tenant_id, artifact.id, "distribution-manifest.json"
            )
            manifest = json.loads(manifest_file.content)
            recorded_hash = manifest.pop("manifest_sha256", None)
            recorded_id = manifest.pop("distribution_id", None)
            if recorded_id != distribution.id:
                errors.append("distribution manifest ID mismatch")
            if recorded_hash != distribution.manifest_sha256:
                errors.append("distribution manifest recorded hash mismatch")
            if _canonical_sha256(manifest) != distribution.manifest_sha256:
                errors.append("distribution manifest content hash mismatch")
            if not errors:
                checks.append("distribution_manifest_verified")
        except (NotFoundError, json.JSONDecodeError) as error:
            errors.append(f"distribution manifest unreadable: {error}")

        dossier = self.get_dossier(tenant_id, distribution.dossier_id)
        release = self._store.get_release(tenant_id, distribution.release_id)
        if dossier.final_distribution_id != distribution.id:
            errors.append("acceptance dossier is not bound to this distribution")
        else:
            checks.append("acceptance_dossier_bound")
        if release.status != ReleaseStatus.RUNNING:
            errors.append(f"Release is not running: {release.status}")
        else:
            target = self._store.get_release_target(tenant_id, release.target_id)
            if target.active_release_id != release.id:
                errors.append("Release is no longer the active target")
            else:
                checks.append("active_release_target_verified")
        for bundle_id, expected_sha256, label in (
            (dossier.source_bundle_id, dossier.source_bundle_sha256, "source"),
            (dossier.handover_bundle_id, dossier.handover_bundle_sha256, "handover"),
            (dossier.dossier_bundle_id, dossier.dossier_bundle_sha256, "dossier"),
        ):
            current = self._artifacts.verify(tenant_id, bundle_id)
            if not current.valid or current.bundle_sha256 != expected_sha256:
                errors.append(f"{label} Bundle verification failed")
            else:
                checks.append(f"{label}_bundle_verified")
        return FinalDistributionVerification(
            distribution_id=distribution.id,
            valid=not errors,
            artifact_bundle_id=artifact.id,
            artifact_bundle_sha256=artifact.bundle_sha256,
            checks=tuple(checks),
            errors=tuple(errors),
        )

    def decide(
        self,
        tenant_id: str,
        dossier_id: str,
        request: FinalAcceptanceDecision,
        actor_id: str,
    ) -> FinalAcceptanceDossier:
        dossier = self.get_dossier(tenant_id, dossier_id)
        if dossier.version != request.expected_version:
            raise ConflictError(
                "acceptance dossier version changed: "
                f"expected {request.expected_version}, actual {dossier.version}"
            )
        if dossier.status != AcceptanceDossierStatus.WAITING_OWNER_ACCEPTANCE:
            raise InvalidTransitionError(
                f"final acceptance decision cannot run from {dossier.status}"
            )
        if dossier.final_distribution_id != request.final_distribution_id:
            raise PolicyViolationError(
                "final acceptance decision references a different distribution"
            )
        distribution = self.get_distribution(
            tenant_id, request.final_distribution_id
        )
        assert_same_project(dossier.project_id, distribution.project_id)
        verification = self.verify_distribution(tenant_id, distribution.id)
        if not verification.valid:
            raise PolicyViolationError(
                f"final distribution verification failed: {verification.errors}"
            )
        accepted = request.decision == FinalAcceptanceDecisionType.ACCEPT
        now = utc_now()
        updated = dossier.model_copy(
            update={
                "status": (
                    AcceptanceDossierStatus.ACCEPTED
                    if accepted
                    else AcceptanceDossierStatus.REJECTED
                ),
                "owner_decision_reason": request.reason.strip(),
                "owner_decision_evidence_refs": tuple(
                    dict.fromkeys(request.evidence_refs)
                ),
                "accepted_by": actor_id if accepted else None,
                "accepted_at": now if accepted else None,
                "version": dossier.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_acceptance_dossier_with_event(
            updated,
            expected_version=dossier.version,
            event_type=(
                "acceptance.owner_accepted"
                if accepted
                else "acceptance.owner_rejected"
            ),
            actor_id=actor_id,
            payload={
                "decision": request.decision.value,
                "reason": request.reason,
                "evidence_refs": request.evidence_refs,
                "final_distribution_id": distribution.id,
                "distribution_manifest_sha256": distribution.manifest_sha256,
                "verification_checks": verification.checks,
            },
        )
        return saved

    def _bind_distribution_to_dossier(
        self,
        dossier: FinalAcceptanceDossier,
        distribution: FinalDistributionBundle,
        actor_id: str,
    ) -> FinalAcceptanceDossier:
        current = self.get_dossier(dossier.tenant_id, dossier.id)
        if current.status == AcceptanceDossierStatus.WAITING_OWNER_ACCEPTANCE:
            if current.final_distribution_id != distribution.id:
                raise ConflictError(
                    "acceptance dossier is already bound to another distribution"
                )
            return current
        if current.status != AcceptanceDossierStatus.READY_FOR_DISTRIBUTION:
            raise InvalidTransitionError(
                f"distribution cannot bind to dossier in {current.status}"
            )
        updated = current.model_copy(
            update={
                "status": AcceptanceDossierStatus.WAITING_OWNER_ACCEPTANCE,
                "final_distribution_id": distribution.id,
                "version": current.version + 1,
                "updated_at": utc_now(),
            }
        )
        saved, _ = self._store.save_acceptance_dossier_with_event(
            updated,
            expected_version=current.version,
            event_type="acceptance.distribution_ready",
            actor_id=actor_id,
            payload={
                "final_distribution_id": distribution.id,
                "artifact_bundle_id": distribution.artifact_bundle_id,
                "artifact_bundle_sha256": distribution.artifact_bundle_sha256,
                "manifest_sha256": distribution.manifest_sha256,
            },
        )
        return saved

    def _copy_bundle_files(
        self, tenant_id: str, bundle_id: str, prefix: str
    ) -> list[ArtifactFileCreate]:
        bundle = self._artifacts.get(tenant_id, bundle_id)
        copied: list[ArtifactFileCreate] = []
        for item in bundle.files:
            content = self._artifacts.read_file(tenant_id, bundle.id, item.path)
            copied.append(
                ArtifactFileCreate(
                    path=f"{prefix}/{item.path}",
                    media_type=item.media_type,
                    executable=item.executable,
                    content=content.content,
                )
            )
        return copied

    @staticmethod
    def _require_distribution_source_files(source: Any) -> None:
        paths = {item.path.casefold() for item in source.files}
        required_exact = {
            "license": "LICENSE",
            "third_party_notices.md": "THIRD_PARTY_NOTICES.md",
        }
        missing = [label for key, label in required_exact.items() if key not in paths]
        if not any(
            path.endswith(("sbom.spdx.json", "sbom.cdx.json")) for path in paths
        ):
            missing.append("SBOM (*.spdx.json or *.cdx.json)")
        lock_names = {
            "uv.lock",
            "requirements.lock",
            "poetry.lock",
            "package-lock.json",
            "pnpm-lock.yaml",
            "yarn.lock",
        }
        if not paths.intersection(lock_names):
            missing.append("dependency lock file")
        if missing:
            raise PolicyViolationError(
                f"source Bundle is not distributable; missing={sorted(missing)}"
            )
