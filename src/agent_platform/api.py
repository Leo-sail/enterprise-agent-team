from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Header, Query, Request
from fastapi.responses import JSONResponse

from . import __version__
from .container import Container, build_container
from .domain import (
    AgentInstance,
    AgentInstanceCreate,
    AgentTemplate,
    ActorPrincipal,
    ArtifactBundle,
    ArtifactBundleCreate,
    ArtifactFileContent,
    ArtifactMaterialization,
    ArtifactVerification,
    AuthenticationMode,
    BuildRunCreate,
    FinalAcceptanceDecision,
    FinalAcceptanceDossier,
    FinalAcceptanceDossierCreate,
    FinalAcceptanceEvent,
    FinalDistributionBundle,
    FinalDistributionCreate,
    FinalDistributionVerification,
    GraphApproval,
    GraphCheckpoint,
    GraphDefinition,
    GraphEvent,
    GraphNodeExecution,
    GraphResume,
    GraphRun,
    GraphRunCreate,
    HarnessCheckpoint,
    HarnessRun,
    HarnessRunCreate,
    HarnessRunEvent,
    HarnessResume,
    IdentityAuditEvent,
    IdentitySession,
    LifecycleDefinition,
    LifecycleDispatchRequest,
    LifecycleDispatchResult,
    LifecycleEvent,
    LifecycleGateDecision,
    LifecycleGateSignature,
    LifecycleReworkRequest,
    LifecycleRun,
    LifecycleRunCreate,
    LifecycleStageAutoRunRequest,
    LifecycleStageAutoRunResult,
    LifecycleStageDefinition,
    LifecycleWorkstreamComplete,
    MachineSessionIssueRequest,
    MemoryCandidateCreate,
    MemoryConfirm,
    MemoryDisposition,
    MemoryEvent,
    MemoryFeedback,
    MemoryReflectionRequest,
    MemoryReflectionRun,
    MemoryRecord,
    MemoryRetentionSweep,
    MemorySearchResult,
    MemorySupersede,
    MemoryUtilityMetrics,
    ModelInvocation,
    ModelInvocationEvent,
    ModelInvocationStatus,
    ModelInvocationSubmit,
    ModelProfile,
    ModelRoutingEvent,
    ModelRoutingPolicy,
    ModelRoutingUpdate,
    OptimizationCandidate,
    OptimizationAutomationRequest,
    OptimizationAutomationResult,
    OptimizationCandidateCreate,
    OptimizationCandidateDecision,
    OptimizationCandidateEvent,
    OptimizationDecisionResult,
    OptimizationDeployment,
    OptimizationDeploymentEvent,
    OptimizationDeploymentMonitor,
    OptimizationEvaluation,
    OptimizationEvaluationSubmit,
    OptimizationFailureObservation,
    OptimizationTargetType,
    OutboxAck,
    OutboxClaim,
    OutboxClaimResult,
    OutboxMessage,
    ProjectCreate,
    ProjectDefinition,
    RoleDefinition,
    RegistryCoverage,
    ReleaseCreate,
    ReleaseDecision,
    ReleaseDeploy,
    ReleaseEvent,
    ReleaseMonitor,
    ReleasePreflight,
    ReleaseRollback,
    ReleaseRun,
    ReleaseTargetState,
    SandboxProfile,
    SandboxRun,
    SandboxRunCancel,
    SandboxRunCreate,
    SandboxRunEvent,
    SandboxRunKind,
    SessionRevokeRequest,
    SessionTokenResponse,
    SoloSessionIssueRequest,
    Task,
    TaskCreate,
    TaskEvent,
    TaskTransition,
    TestRunCreate,
    ToolDefinition,
    ToolExecutionRecord,
    ToolExecutionLedgerEntry,
    ToolExecutionStatus,
    ToolReconciliationEvent,
    ToolReconciliationOutcome,
    ToolReconciliationRequest,
    WorkClaim,
    WorkComplete,
    WorkFail,
    WorkHeartbeat,
    WorkItem,
    WorkItemCreate,
    WorkItemType,
    WorkerRunRequest,
    WorkerRunResult,
    WorkflowCompositionCatalog,
    WorkflowRecommendation,
    WorkflowRecommendationRequest,
)
from .errors import (
    AuthenticationError,
    ConflictError,
    DomainError,
    InvalidTransitionError,
    NotFoundError,
    PersistenceError,
    PolicyViolationError,
)
from .sandbox import BUILD_PROFILE_ID, TEST_PROFILE_ID
from .project_isolation import bind_project


TenantId = Annotated[str, Header(alias="X-Tenant-ID", min_length=2, max_length=120)]
AuthorizationHeader = Annotated[str | None, Header(alias="Authorization")]
DevelopmentActorHeader = Annotated[str | None, Header(alias="X-Actor-ID", max_length=160)]
BootstrapSecretHeader = Annotated[
    str | None,
    Header(alias="X-Solo-Bootstrap-Secret", max_length=1000),
]


def get_container(request: Request) -> Container:
    return request.app.state.container


def resolve_actor_id(
    request: Request,
    tenant_id: TenantId,
    authorization: AuthorizationHeader = None,
    development_actor_id: DevelopmentActorHeader = None,
) -> str:
    container = get_container(request)
    existing = getattr(request.state, "actor_principal", None)
    if isinstance(existing, ActorPrincipal):
        if existing.tenant_id != tenant_id:
            raise AuthenticationError("authenticated actor tenant mismatch")
        return existing.actor_id
    principal = container.identity.authenticate(
        tenant_id,
        authorization=authorization,
        development_actor_id=development_actor_id,
    )
    container.identity.authorize_request(principal, request.method, request.url.path)
    request.state.actor_principal = principal
    return principal.actor_id


ActorId = Annotated[str, Depends(resolve_actor_id)]


def get_actor_principal(request: Request) -> ActorPrincipal:
    principal = getattr(request.state, "actor_principal", None)
    if not isinstance(principal, ActorPrincipal):
        raise AuthenticationError("authenticated actor principal is unavailable")
    return principal


def _error_status(error: DomainError) -> int:
    if isinstance(error, AuthenticationError):
        return 401
    if isinstance(error, NotFoundError):
        return 404
    if isinstance(error, ConflictError):
        return 409
    if isinstance(error, InvalidTransitionError):
        return 422
    if isinstance(error, PolicyViolationError):
        return 403
    if isinstance(error, PersistenceError):
        return 503
    return 400


def create_api_router() -> APIRouter:
    router = APIRouter(prefix="/v1")

    @router.post("/projects/ensure", response_model=ProjectDefinition, status_code=201)
    def ensure_project(
        payload: ProjectCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ProjectDefinition:
        return get_container(request).projects.ensure(tenant_id, payload, actor_id)

    @router.get("/projects/{project_id}", response_model=ProjectDefinition)
    def get_project(
        project_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ProjectDefinition:
        del actor_id
        return get_container(request).projects.get(tenant_id, project_id)

    @router.post(
        "/auth/solo-session",
        response_model=SessionTokenResponse,
        status_code=201,
    )
    def issue_solo_session(
        payload: SoloSessionIssueRequest,
        request: Request,
        bootstrap_secret: BootstrapSecretHeader = None,
    ) -> SessionTokenResponse:
        return get_container(request).identity.issue_solo_session(
            payload,
            bootstrap_secret,
        )

    @router.get("/auth/me", response_model=ActorPrincipal)
    def get_current_actor(
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ActorPrincipal:
        del tenant_id, actor_id
        return get_actor_principal(request)

    @router.post(
        "/auth/machine-sessions",
        response_model=SessionTokenResponse,
        status_code=201,
    )
    def issue_machine_session(
        payload: MachineSessionIssueRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> SessionTokenResponse:
        del actor_id
        return get_container(request).identity.issue_machine_session(
            tenant_id,
            payload,
            get_actor_principal(request),
        )

    @router.post(
        "/auth/sessions/{session_id}/revoke",
        response_model=IdentitySession,
    )
    def revoke_identity_session(
        session_id: str,
        payload: SessionRevokeRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> IdentitySession:
        del actor_id
        return get_container(request).identity.revoke_session(
            tenant_id,
            session_id,
            payload,
            get_actor_principal(request),
        )

    @router.get("/auth/events", response_model=list[IdentityAuditEvent])
    def list_identity_events(
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[IdentityAuditEvent]:
        del actor_id
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="identity.read_audit_events",
            step_up=False,
        )
        return list(container.identity.events(tenant_id))

    @router.get("/roles", response_model=list[RoleDefinition])
    def list_roles(request: Request) -> list[RoleDefinition]:
        return list(get_container(request).registry.roles())

    @router.get("/agent-templates", response_model=list[AgentTemplate])
    def list_agent_templates(request: Request) -> list[AgentTemplate]:
        return list(get_container(request).registry.templates())

    @router.get("/organization-coverage", response_model=RegistryCoverage)
    def get_organization_coverage(request: Request) -> RegistryCoverage:
        return get_container(request).registry.coverage()

    @router.get("/lifecycle", response_model=LifecycleDefinition)
    def get_lifecycle(request: Request) -> LifecycleDefinition:
        return get_container(request).registry.lifecycle()

    @router.get(
        "/workflow-compositions", response_model=WorkflowCompositionCatalog
    )
    def get_workflow_compositions(request: Request) -> WorkflowCompositionCatalog:
        return get_container(request).workflows.catalog()

    @router.post(
        "/workflow-recommendations", response_model=WorkflowRecommendation
    )
    def recommend_workflow(
        payload: WorkflowRecommendationRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> WorkflowRecommendation:
        del actor_id
        return get_container(request).workflows.recommend(tenant_id, payload)

    @router.get("/lifecycle-stages", response_model=list[LifecycleStageDefinition])
    def list_lifecycle_stages(request: Request) -> list[LifecycleStageDefinition]:
        return list(get_container(request).registry.lifecycle_stages())

    @router.get(
        "/lifecycle-stages/{code}", response_model=LifecycleStageDefinition
    )
    def get_lifecycle_stage(
        code: str, request: Request
    ) -> LifecycleStageDefinition:
        return get_container(request).registry.lifecycle_stage(code)

    @router.post("/lifecycle-runs", response_model=LifecycleRun, status_code=201)
    def create_lifecycle_run(
        payload: LifecycleRunCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> LifecycleRun:
        return get_container(request).lifecycle.create(tenant_id, payload, actor_id)

    @router.get("/lifecycle-runs", response_model=list[LifecycleRun])
    def list_lifecycle_runs(
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
        project_id: Annotated[str | None, Query(max_length=160)] = None,
    ) -> list[LifecycleRun]:
        del actor_id
        return list(
            get_container(request).lifecycle.list(
                tenant_id,
                project_id=project_id,
            )
        )

    @router.get("/lifecycle-runs/{run_id}", response_model=LifecycleRun)
    def get_lifecycle_run(
        run_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> LifecycleRun:
        del actor_id
        return get_container(request).lifecycle.get(tenant_id, run_id)

    @router.get(
        "/lifecycle-runs/{run_id}/events",
        response_model=list[LifecycleEvent],
    )
    def list_lifecycle_run_events(
        run_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[LifecycleEvent]:
        del actor_id
        return list(get_container(request).lifecycle.events(tenant_id, run_id))

    @router.get(
        "/lifecycle-runs/{run_id}/gate-signatures",
        response_model=list[LifecycleGateSignature],
    )
    def list_lifecycle_gate_signatures(
        run_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[LifecycleGateSignature]:
        del actor_id
        return list(get_container(request).lifecycle.signatures(tenant_id, run_id))

    @router.post(
        "/lifecycle-runs/{run_id}/workstreams/complete",
        response_model=LifecycleRun,
    )
    def complete_lifecycle_workstream(
        run_id: str,
        payload: LifecycleWorkstreamComplete,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> LifecycleRun:
        return get_container(request).lifecycle.submit_workstream(
            tenant_id,
            run_id,
            payload,
            actor_id,
        )

    @router.post(
        "/lifecycle-runs/{run_id}/gate-signatures",
        response_model=LifecycleRun,
    )
    def sign_lifecycle_gate(
        run_id: str,
        payload: LifecycleGateDecision,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> LifecycleRun:
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="lifecycle.sign_gate",
            step_up=True,
        )
        return container.lifecycle.decide_gate(tenant_id, run_id, payload, actor_id)

    @router.post(
        "/lifecycle-runs/{run_id}/rework",
        response_model=LifecycleRun,
    )
    def request_lifecycle_rework(
        run_id: str,
        payload: LifecycleReworkRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> LifecycleRun:
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="lifecycle.request_rework",
            step_up=True,
        )
        return container.lifecycle.request_rework(
            tenant_id,
            run_id,
            payload,
            actor_id,
        )

    @router.post(
        "/lifecycle-runs/{run_id}/dispatch",
        response_model=LifecycleDispatchResult,
    )
    def dispatch_lifecycle_workstreams(
        run_id: str,
        payload: LifecycleDispatchRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> LifecycleDispatchResult:
        return get_container(request).lifecycle_automation.dispatch(
            tenant_id,
            run_id,
            payload,
            actor_id,
        )

    @router.post(
        "/lifecycle-runs/{run_id}/run-stage",
        response_model=LifecycleStageAutoRunResult,
    )
    def run_lifecycle_stage(
        run_id: str,
        payload: LifecycleStageAutoRunRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> LifecycleStageAutoRunResult:
        if payload.worker_id != actor_id:
            raise PolicyViolationError("lifecycle worker must match authenticated Actor")
        container = get_container(request)
        dispatched = container.lifecycle_automation.dispatch(
            tenant_id,
            run_id,
            LifecycleDispatchRequest(
                expected_version=payload.expected_version,
                max_attempts=payload.max_attempts,
            ),
            actor_id,
        )
        results = container.worker.run_until_idle(
            tenant_id,
            WorkerRunRequest(
                worker_id=payload.worker_id,
                supported_types=(WorkItemType.LIFECYCLE_WORKSTREAM,),
            ),
            max_items=payload.max_items,
        )
        return LifecycleStageAutoRunResult(
            lifecycle_run=container.lifecycle.get(tenant_id, run_id),
            dispatched_work_items=dispatched.work_items,
            worker_results=results,
        )

    @router.post("/agent-instances", response_model=AgentInstance, status_code=201)
    def create_agent_instance(
        payload: AgentInstanceCreate,
        request: Request,
        tenant_id: TenantId,
    ) -> AgentInstance:
        return get_container(request).registry.create_instance(tenant_id, payload)

    @router.get("/tools", response_model=list[ToolDefinition])
    def list_tools(request: Request) -> list[ToolDefinition]:
        return list(get_container(request).harness.tools())

    @router.post(
        "/artifact-bundles",
        response_model=ArtifactBundle,
        status_code=201,
    )
    def create_artifact_bundle(
        payload: ArtifactBundleCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ArtifactBundle:
        return get_container(request).artifacts.create(tenant_id, payload, actor_id)

    @router.get("/artifact-bundles", response_model=list[ArtifactBundle])
    def list_artifact_bundles(
        request: Request,
        tenant_id: TenantId,
        task_id: Annotated[str | None, Query(max_length=160)] = None,
    ) -> list[ArtifactBundle]:
        return list(
            get_container(request).artifacts.list(tenant_id, task_id=task_id)
        )

    @router.get("/artifact-bundles/{bundle_id}", response_model=ArtifactBundle)
    def get_artifact_bundle(
        bundle_id: str,
        request: Request,
        tenant_id: TenantId,
    ) -> ArtifactBundle:
        return get_container(request).artifacts.get(tenant_id, bundle_id)

    @router.get(
        "/artifact-bundles/{bundle_id}/file",
        response_model=ArtifactFileContent,
    )
    def read_artifact_file(
        bundle_id: str,
        request: Request,
        tenant_id: TenantId,
        path: Annotated[str, Query(min_length=1, max_length=240)],
    ) -> ArtifactFileContent:
        return get_container(request).artifacts.read_file(tenant_id, bundle_id, path)

    @router.post(
        "/artifact-bundles/{bundle_id}/verify",
        response_model=ArtifactVerification,
    )
    def verify_artifact_bundle(
        bundle_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ArtifactVerification:
        del actor_id
        return get_container(request).artifacts.verify(tenant_id, bundle_id)

    @router.post(
        "/artifact-bundles/{bundle_id}/materialize",
        response_model=ArtifactMaterialization,
    )
    def materialize_artifact_bundle(
        bundle_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ArtifactMaterialization:
        del actor_id
        return get_container(request).artifacts.materialize(tenant_id, bundle_id)

    @router.get("/sandbox-profiles", response_model=list[SandboxProfile])
    def list_sandbox_profiles(request: Request) -> list[SandboxProfile]:
        return list(get_container(request).sandbox.profiles())

    @router.post(
        "/sandbox-runs",
        response_model=SandboxRun,
        status_code=202,
    )
    def create_sandbox_run(
        payload: SandboxRunCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> SandboxRun:
        return get_container(request).sandbox.submit(tenant_id, payload, actor_id)

    @router.post("/build-runs", response_model=SandboxRun, status_code=202)
    def create_build_run(
        payload: BuildRunCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> SandboxRun:
        return get_container(request).sandbox.submit(
            tenant_id,
            SandboxRunCreate(
                bundle_id=payload.bundle_id,
                profile_id=BUILD_PROFILE_ID,
                timeout_seconds=payload.timeout_seconds,
                execution_key=payload.execution_key,
            ),
            actor_id,
        )

    @router.post("/test-runs", response_model=SandboxRun, status_code=202)
    def create_test_run(
        payload: TestRunCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> SandboxRun:
        return get_container(request).sandbox.submit(
            tenant_id,
            SandboxRunCreate(
                bundle_id=payload.bundle_id,
                profile_id=TEST_PROFILE_ID,
                timeout_seconds=payload.timeout_seconds,
                execution_key=payload.execution_key,
            ),
            actor_id,
        )

    @router.get("/sandbox-runs", response_model=list[SandboxRun])
    def list_sandbox_runs(
        request: Request,
        tenant_id: TenantId,
        task_id: Annotated[str | None, Query(max_length=160)] = None,
        kind: Annotated[SandboxRunKind | None, Query()] = None,
    ) -> list[SandboxRun]:
        return list(
            get_container(request).sandbox.list(
                tenant_id,
                task_id=task_id,
                kind=kind,
            )
        )

    @router.get("/build-runs", response_model=list[SandboxRun])
    def list_build_runs(
        request: Request,
        tenant_id: TenantId,
        task_id: Annotated[str | None, Query(max_length=160)] = None,
    ) -> list[SandboxRun]:
        return list(
            get_container(request).sandbox.list(
                tenant_id,
                task_id=task_id,
                kind=SandboxRunKind.BUILD,
            )
        )

    @router.get("/test-runs", response_model=list[SandboxRun])
    def list_test_runs(
        request: Request,
        tenant_id: TenantId,
        task_id: Annotated[str | None, Query(max_length=160)] = None,
    ) -> list[SandboxRun]:
        return list(
            get_container(request).sandbox.list(
                tenant_id,
                task_id=task_id,
                kind=SandboxRunKind.TEST,
            )
        )

    @router.get("/sandbox-runs/{run_id}", response_model=SandboxRun)
    def get_sandbox_run(
        run_id: str,
        request: Request,
        tenant_id: TenantId,
    ) -> SandboxRun:
        return get_container(request).sandbox.get(tenant_id, run_id)

    @router.get(
        "/sandbox-runs/{run_id}/events",
        response_model=list[SandboxRunEvent],
    )
    def list_sandbox_run_events(
        run_id: str,
        request: Request,
        tenant_id: TenantId,
    ) -> list[SandboxRunEvent]:
        return list(get_container(request).sandbox.events(tenant_id, run_id))

    @router.post("/sandbox-runs/{run_id}/cancel", response_model=SandboxRun)
    def cancel_sandbox_run(
        run_id: str,
        payload: SandboxRunCancel,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> SandboxRun:
        return get_container(request).sandbox.cancel(
            tenant_id,
            run_id,
            payload,
            actor_id,
        )

    @router.post("/releases", response_model=ReleaseRun, status_code=201)
    def create_release(
        payload: ReleaseCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ReleaseRun:
        return get_container(request).releases.create(tenant_id, payload, actor_id)

    @router.get("/releases", response_model=list[ReleaseRun])
    def list_releases(request: Request, tenant_id: TenantId) -> list[ReleaseRun]:
        return list(get_container(request).releases.list(tenant_id))

    @router.get("/releases/{release_id}", response_model=ReleaseRun)
    def get_release(
        release_id: str, request: Request, tenant_id: TenantId
    ) -> ReleaseRun:
        return get_container(request).releases.get(tenant_id, release_id)

    @router.get("/releases/{release_id}/events", response_model=list[ReleaseEvent])
    def list_release_events(
        release_id: str, request: Request, tenant_id: TenantId
    ) -> list[ReleaseEvent]:
        return list(get_container(request).releases.events(tenant_id, release_id))

    @router.get("/release-targets", response_model=list[ReleaseTargetState])
    def list_release_targets(
        request: Request, tenant_id: TenantId
    ) -> list[ReleaseTargetState]:
        return list(get_container(request).releases.targets(tenant_id))

    @router.post("/releases/{release_id}/preflight", response_model=ReleaseRun)
    def preflight_release(
        release_id: str,
        payload: ReleasePreflight,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ReleaseRun:
        return get_container(request).releases.preflight(
            tenant_id, release_id, payload, actor_id
        )

    @router.post("/releases/{release_id}/decision", response_model=ReleaseRun)
    def decide_release(
        release_id: str,
        payload: ReleaseDecision,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ReleaseRun:
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="release.production_approval",
            step_up=True,
        )
        return container.releases.decide(tenant_id, release_id, payload, actor_id)

    @router.post("/releases/{release_id}/deploy", response_model=ReleaseRun)
    def deploy_release(
        release_id: str,
        payload: ReleaseDeploy,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ReleaseRun:
        return get_container(request).releases.deploy(
            tenant_id, release_id, payload, actor_id
        )

    @router.post("/releases/{release_id}/monitor", response_model=ReleaseRun)
    def monitor_release(
        release_id: str,
        payload: ReleaseMonitor,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ReleaseRun:
        return get_container(request).releases.monitor(
            tenant_id, release_id, payload, actor_id
        )

    @router.post("/releases/{release_id}/rollback", response_model=ReleaseRun)
    def rollback_release(
        release_id: str,
        payload: ReleaseRollback,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ReleaseRun:
        return get_container(request).releases.rollback(
            tenant_id, release_id, payload, actor_id
        )

    @router.post(
        "/acceptance-dossiers",
        response_model=FinalAcceptanceDossier,
        status_code=201,
    )
    def create_acceptance_dossier(
        payload: FinalAcceptanceDossierCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> FinalAcceptanceDossier:
        return get_container(request).completion.create_dossier(
            tenant_id, payload, actor_id
        )

    @router.get(
        "/acceptance-dossiers", response_model=list[FinalAcceptanceDossier]
    )
    def list_acceptance_dossiers(
        request: Request, tenant_id: TenantId
    ) -> list[FinalAcceptanceDossier]:
        return list(get_container(request).completion.list_dossiers(tenant_id))

    @router.get(
        "/acceptance-dossiers/{dossier_id}",
        response_model=FinalAcceptanceDossier,
    )
    def get_acceptance_dossier(
        dossier_id: str, request: Request, tenant_id: TenantId
    ) -> FinalAcceptanceDossier:
        return get_container(request).completion.get_dossier(tenant_id, dossier_id)

    @router.get(
        "/acceptance-dossiers/{dossier_id}/events",
        response_model=list[FinalAcceptanceEvent],
    )
    def list_acceptance_events(
        dossier_id: str, request: Request, tenant_id: TenantId
    ) -> list[FinalAcceptanceEvent]:
        return list(
            get_container(request).completion.dossier_events(tenant_id, dossier_id)
        )

    @router.post(
        "/acceptance-dossiers/{dossier_id}/decision",
        response_model=FinalAcceptanceDossier,
    )
    def decide_final_acceptance(
        dossier_id: str,
        payload: FinalAcceptanceDecision,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> FinalAcceptanceDossier:
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="acceptance.final_owner_decision",
            step_up=True,
        )
        return container.completion.decide(
            tenant_id, dossier_id, payload, actor_id
        )

    @router.post(
        "/final-distributions",
        response_model=FinalDistributionBundle,
        status_code=201,
    )
    def create_final_distribution(
        payload: FinalDistributionCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> FinalDistributionBundle:
        return get_container(request).completion.create_distribution(
            tenant_id, payload, actor_id
        )

    @router.get(
        "/final-distributions", response_model=list[FinalDistributionBundle]
    )
    def list_final_distributions(
        request: Request, tenant_id: TenantId
    ) -> list[FinalDistributionBundle]:
        return list(get_container(request).completion.list_distributions(tenant_id))

    @router.get(
        "/final-distributions/{distribution_id}",
        response_model=FinalDistributionBundle,
    )
    def get_final_distribution(
        distribution_id: str, request: Request, tenant_id: TenantId
    ) -> FinalDistributionBundle:
        return get_container(request).completion.get_distribution(
            tenant_id, distribution_id
        )

    @router.post(
        "/final-distributions/{distribution_id}/verify",
        response_model=FinalDistributionVerification,
    )
    def verify_final_distribution(
        distribution_id: str, request: Request, tenant_id: TenantId
    ) -> FinalDistributionVerification:
        return get_container(request).completion.verify_distribution(
            tenant_id, distribution_id
        )

    @router.get("/tool-ledger", response_model=list[ToolExecutionLedgerEntry])
    def list_tenant_tool_ledger(
        request: Request,
        tenant_id: TenantId,
        status: Annotated[ToolExecutionStatus | None, Query()] = None,
    ) -> list[ToolExecutionLedgerEntry]:
        return list(
            get_container(request).reconciliation.list(
                tenant_id,
                status=status,
            )
        )

    @router.get(
        "/tool-ledger/{execution_key}",
        response_model=ToolExecutionLedgerEntry,
    )
    def get_tool_ledger_entry(
        execution_key: str,
        request: Request,
        tenant_id: TenantId,
    ) -> ToolExecutionLedgerEntry:
        return get_container(request).reconciliation.get(tenant_id, execution_key)

    @router.get(
        "/tool-ledger/{execution_key}/reconciliations",
        response_model=list[ToolReconciliationEvent],
    )
    def list_tool_reconciliations(
        execution_key: str,
        request: Request,
        tenant_id: TenantId,
    ) -> list[ToolReconciliationEvent]:
        return list(
            get_container(request).reconciliation.events(tenant_id, execution_key)
        )

    @router.post(
        "/tool-ledger/{execution_key}/reconcile",
        response_model=ToolReconciliationOutcome,
    )
    def reconcile_tool_execution(
        execution_key: str,
        payload: ToolReconciliationRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ToolReconciliationOutcome:
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="tool.reconcile_external_side_effect",
            step_up=True,
        )
        return container.reconciliation.reconcile(
            tenant_id,
            execution_key,
            payload,
            actor_id,
        )

    @router.get("/models", response_model=list[ModelProfile])
    def list_models(request: Request) -> list[ModelProfile]:
        return list(get_container(request).routing.models())

    @router.get("/model-routing", response_model=ModelRoutingPolicy)
    def get_model_routing(request: Request, tenant_id: TenantId) -> ModelRoutingPolicy:
        return get_container(request).routing.policy(tenant_id)

    @router.put("/model-routing", response_model=ModelRoutingPolicy)
    def update_model_routing(
        payload: ModelRoutingUpdate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ModelRoutingPolicy:
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="model_routing.update_policy",
            step_up=True,
        )
        return container.routing.update(tenant_id, payload, actor_id)

    @router.get("/model-routing/events", response_model=list[ModelRoutingEvent])
    def list_model_routing_events(
        request: Request, tenant_id: TenantId
    ) -> list[ModelRoutingEvent]:
        return list(get_container(request).routing.events(tenant_id))

    @router.post(
        "/optimization-candidates",
        response_model=OptimizationCandidate,
        status_code=201,
    )
    def create_optimization_candidate(
        payload: OptimizationCandidateCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OptimizationCandidate:
        return get_container(request).optimization.create_candidate(
            tenant_id,
            payload,
            actor_id,
        )

    @router.post(
        "/optimization-cycles/run",
        response_model=OptimizationAutomationResult,
    )
    def run_optimization_cycle(
        payload: OptimizationAutomationRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OptimizationAutomationResult:
        return get_container(request).optimization_automation.run_cycle(
            tenant_id,
            payload,
            actor_id,
        )

    @router.get(
        "/optimization-observations",
        response_model=list[OptimizationFailureObservation],
    )
    def list_optimization_observations(
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[OptimizationFailureObservation]:
        del actor_id
        return list(
            get_container(request).optimization_automation.observations(tenant_id)
        )

    @router.get(
        "/optimization-candidates",
        response_model=list[OptimizationCandidate],
    )
    def list_optimization_candidates(
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
        target_type: OptimizationTargetType | None = None,
        target_id: str | None = Query(default=None, max_length=200),
    ) -> list[OptimizationCandidate]:
        del actor_id
        return list(
            get_container(request).optimization.candidates(
                tenant_id,
                target_type=target_type,
                target_id=target_id,
            )
        )

    @router.get(
        "/optimization-candidates/{candidate_id}",
        response_model=OptimizationCandidate,
    )
    def get_optimization_candidate(
        candidate_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OptimizationCandidate:
        del actor_id
        return get_container(request).optimization.get_candidate(
            tenant_id, candidate_id
        )

    @router.get(
        "/optimization-candidates/{candidate_id}/events",
        response_model=list[OptimizationCandidateEvent],
    )
    def list_optimization_candidate_events(
        candidate_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[OptimizationCandidateEvent]:
        del actor_id
        return list(
            get_container(request).optimization.candidate_events(
                tenant_id, candidate_id
            )
        )

    @router.get(
        "/optimization-candidates/{candidate_id}/evaluations",
        response_model=list[OptimizationEvaluation],
    )
    def list_optimization_evaluations(
        candidate_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[OptimizationEvaluation]:
        del actor_id
        return list(
            get_container(request).optimization.evaluations(
                tenant_id, candidate_id
            )
        )

    @router.post(
        "/optimization-candidates/{candidate_id}/evaluations",
        response_model=OptimizationCandidate,
    )
    def submit_optimization_evaluation(
        candidate_id: str,
        payload: OptimizationEvaluationSubmit,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OptimizationCandidate:
        return get_container(request).optimization.submit_evaluation(
            tenant_id,
            candidate_id,
            payload,
            actor_id,
        )

    @router.post(
        "/optimization-candidates/{candidate_id}/decision",
        response_model=OptimizationDecisionResult,
    )
    def decide_optimization_candidate(
        candidate_id: str,
        payload: OptimizationCandidateDecision,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OptimizationDecisionResult:
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="optimization.promote_candidate",
            step_up=True,
        )
        candidate, deployment = container.optimization.decide_candidate(
            tenant_id,
            candidate_id,
            payload,
            actor_id,
        )
        return OptimizationDecisionResult(
            candidate=candidate,
            deployment=deployment,
        )

    @router.get(
        "/optimization-deployments",
        response_model=list[OptimizationDeployment],
    )
    def list_optimization_deployments(
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[OptimizationDeployment]:
        del actor_id
        return list(get_container(request).optimization.deployments(tenant_id))

    @router.get(
        "/optimization-deployments/{deployment_id}",
        response_model=OptimizationDeployment,
    )
    def get_optimization_deployment(
        deployment_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OptimizationDeployment:
        del actor_id
        return get_container(request).optimization.get_deployment(
            tenant_id, deployment_id
        )

    @router.get(
        "/optimization-deployments/{deployment_id}/events",
        response_model=list[OptimizationDeploymentEvent],
    )
    def list_optimization_deployment_events(
        deployment_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[OptimizationDeploymentEvent]:
        del actor_id
        return list(
            get_container(request).optimization.deployment_events(
                tenant_id, deployment_id
            )
        )

    @router.post(
        "/optimization-deployments/{deployment_id}/monitor",
        response_model=OptimizationDeployment,
    )
    def monitor_optimization_deployment(
        deployment_id: str,
        payload: OptimizationDeploymentMonitor,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OptimizationDeployment:
        return get_container(request).optimization.monitor_deployment(
            tenant_id,
            deployment_id,
            payload,
            actor_id,
        )

    @router.post("/work-items", response_model=WorkItem, status_code=201)
    def create_work_item(
        payload: WorkItemCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> WorkItem:
        del actor_id
        return get_container(request).queue.create(tenant_id, payload)

    @router.get("/work-items/{item_id}", response_model=WorkItem)
    def get_work_item(
        item_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> WorkItem:
        del actor_id
        return get_container(request).queue.get(tenant_id, item_id)

    @router.post("/work-items/claim", response_model=WorkItem | None)
    def claim_work_item(
        payload: WorkClaim,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> WorkItem | None:
        if payload.worker_id != actor_id:
            raise PolicyViolationError("work claimant must match X-Actor-ID")
        return get_container(request).queue.claim(tenant_id, payload)

    @router.post("/work-items/{item_id}/heartbeat", response_model=WorkItem)
    def heartbeat_work_item(
        item_id: str,
        payload: WorkHeartbeat,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> WorkItem:
        if payload.worker_id != actor_id:
            raise PolicyViolationError("work lease owner must match X-Actor-ID")
        return get_container(request).queue.heartbeat(tenant_id, item_id, payload)

    @router.post("/work-items/{item_id}/complete", response_model=WorkItem)
    def complete_work_item(
        item_id: str,
        payload: WorkComplete,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> WorkItem:
        if payload.worker_id != actor_id:
            raise PolicyViolationError("work completer must match X-Actor-ID")
        return get_container(request).queue.complete(tenant_id, item_id, payload)

    @router.post("/work-items/{item_id}/fail", response_model=WorkItem)
    def fail_work_item(
        item_id: str,
        payload: WorkFail,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> WorkItem:
        if payload.worker_id != actor_id:
            raise PolicyViolationError("work failure reporter must match X-Actor-ID")
        return get_container(request).queue.fail(tenant_id, item_id, payload)

    @router.post("/outbox/claim", response_model=OutboxClaimResult)
    def claim_outbox_messages(
        payload: OutboxClaim,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OutboxClaimResult:
        if payload.publisher_id != actor_id:
            raise PolicyViolationError("outbox publisher must match X-Actor-ID")
        return get_container(request).queue.claim_outbox(tenant_id, payload)

    @router.post("/outbox/{message_id}/ack", response_model=OutboxMessage)
    def acknowledge_outbox_message(
        message_id: str,
        payload: OutboxAck,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> OutboxMessage:
        if payload.publisher_id != actor_id:
            raise PolicyViolationError("outbox acknowledger must match X-Actor-ID")
        return get_container(request).queue.ack_outbox(tenant_id, message_id, payload)

    @router.post("/workers/run-once", response_model=WorkerRunResult)
    def run_worker_once(
        payload: WorkerRunRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> WorkerRunResult:
        if payload.worker_id != actor_id:
            raise PolicyViolationError("worker must match X-Actor-ID")
        return get_container(request).worker.run_once(tenant_id, payload)

    @router.post("/tasks", response_model=Task, status_code=201)
    def create_task(
        payload: TaskCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> Task:
        return get_container(request).tasks.create(tenant_id, payload, actor_id)

    @router.get("/tasks/{task_id}", response_model=Task)
    def get_task(task_id: str, request: Request, tenant_id: TenantId) -> Task:
        return get_container(request).tasks.get(tenant_id, task_id)

    @router.get("/tasks/{task_id}/events", response_model=list[TaskEvent])
    def list_task_events(
        task_id: str,
        request: Request,
        tenant_id: TenantId,
    ) -> list[TaskEvent]:
        return list(get_container(request).tasks.events(tenant_id, task_id))

    @router.post("/tasks/{task_id}/transitions", response_model=Task)
    def transition_task(
        task_id: str,
        payload: TaskTransition,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> Task:
        if payload.actor_id != actor_id:
            raise PolicyViolationError("transition actor must match X-Actor-ID")
        return get_container(request).tasks.transition(tenant_id, task_id, payload)

    @router.post("/harness-runs", response_model=HarnessRun, status_code=201)
    def execute_harness(
        payload: HarnessRunCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> HarnessRun:
        return get_container(request).harness.execute(tenant_id, payload, actor_id)

    @router.get("/harness-runs/{run_id}", response_model=HarnessRun)
    def get_harness_run(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> HarnessRun:
        return get_container(request).harness.get(tenant_id, run_id)

    @router.post("/harness-runs/{run_id}/resume", response_model=HarnessRun)
    def resume_harness_run(
        run_id: str,
        payload: HarnessResume,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> HarnessRun:
        container = get_container(request)
        run = container.harness.resume(
            tenant_id,
            run_id,
            payload,
            actor_id,
        )
        container.lifecycle_automation.settle_harness(tenant_id, run.id, actor_id)
        return run

    @router.get("/harness-runs/{run_id}/events", response_model=list[HarnessRunEvent])
    def list_harness_events(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> list[HarnessRunEvent]:
        return list(get_container(request).harness.events(tenant_id, run_id))

    @router.get(
        "/harness-runs/{run_id}/checkpoints",
        response_model=list[HarnessCheckpoint],
    )
    def list_harness_checkpoints(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> list[HarnessCheckpoint]:
        return list(get_container(request).harness.checkpoints(tenant_id, run_id))

    @router.get("/model-invocations", response_model=list[ModelInvocation])
    def list_model_invocations(
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
        status: ModelInvocationStatus | None = None,
    ) -> list[ModelInvocation]:
        del actor_id
        return list(
            get_container(request).model_invocations.list(
                tenant_id,
                status=status,
            )
        )

    @router.get(
        "/model-invocations/{invocation_id}",
        response_model=ModelInvocation,
    )
    def get_model_invocation(
        invocation_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ModelInvocation:
        del actor_id
        return get_container(request).model_invocations.get(
            tenant_id, invocation_id
        )

    @router.get(
        "/model-invocations/{invocation_id}/events",
        response_model=list[ModelInvocationEvent],
    )
    def list_model_invocation_events(
        invocation_id: str,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[ModelInvocationEvent]:
        del actor_id
        return list(
            get_container(request).model_invocations.events(
                tenant_id, invocation_id
            )
        )

    @router.post(
        "/model-invocations/{invocation_id}/submit",
        response_model=ModelInvocation,
    )
    def submit_model_invocation(
        invocation_id: str,
        payload: ModelInvocationSubmit,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> ModelInvocation:
        return get_container(request).model_invocations.submit(
            tenant_id,
            invocation_id,
            payload,
            actor_id,
        )

    @router.get(
        "/harness-runs/{run_id}/tool-executions",
        response_model=list[ToolExecutionRecord],
    )
    def list_tool_executions(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> list[ToolExecutionRecord]:
        return list(get_container(request).harness.tool_executions(tenant_id, run_id))

    @router.get(
        "/harness-runs/{run_id}/tool-ledger",
        response_model=list[ToolExecutionLedgerEntry],
    )
    def list_harness_tool_ledger(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> list[ToolExecutionLedgerEntry]:
        return list(get_container(request).harness.tool_ledger(tenant_id, run_id))

    @router.get("/graphs", response_model=list[GraphDefinition])
    def list_graphs(request: Request) -> list[GraphDefinition]:
        return list(get_container(request).graph.definitions())

    @router.post("/graph-runs", response_model=GraphRun, status_code=201)
    def start_graph_run(
        payload: GraphRunCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> GraphRun:
        return get_container(request).graph.start(tenant_id, payload, actor_id)

    @router.get("/graph-runs/{run_id}", response_model=GraphRun)
    def get_graph_run(run_id: str, request: Request, tenant_id: TenantId) -> GraphRun:
        return get_container(request).graph.get(tenant_id, run_id)

    @router.post("/graph-runs/{run_id}/resume", response_model=GraphRun)
    def resume_graph_run(
        run_id: str,
        payload: GraphResume,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> GraphRun:
        return get_container(request).graph.resume(tenant_id, run_id, payload, actor_id)

    @router.post("/graph-runs/{run_id}/approval", response_model=GraphRun)
    def approve_graph_run(
        run_id: str,
        payload: GraphApproval,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> GraphRun:
        if payload.approver_id != actor_id:
            raise PolicyViolationError("Graph approver must match X-Actor-ID")
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="graph.production_approval",
            step_up=True,
        )
        return container.graph.approve(tenant_id, run_id, payload)

    @router.get("/graph-runs/{run_id}/events", response_model=list[GraphEvent])
    def list_graph_events(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> list[GraphEvent]:
        return list(get_container(request).graph.events(tenant_id, run_id))

    @router.get(
        "/graph-runs/{run_id}/checkpoints",
        response_model=list[GraphCheckpoint],
    )
    def list_graph_checkpoints(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> list[GraphCheckpoint]:
        return list(get_container(request).graph.checkpoints(tenant_id, run_id))

    @router.get(
        "/graph-runs/{run_id}/node-executions",
        response_model=list[GraphNodeExecution],
    )
    def list_graph_node_executions(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> list[GraphNodeExecution]:
        return list(get_container(request).graph.node_executions(tenant_id, run_id))

    @router.get(
        "/graph-runs/{run_id}/tool-ledger",
        response_model=list[ToolExecutionLedgerEntry],
    )
    def list_graph_tool_ledger(
        run_id: str, request: Request, tenant_id: TenantId
    ) -> list[ToolExecutionLedgerEntry]:
        return list(get_container(request).graph.tool_ledger(tenant_id, run_id))

    @router.post("/memories/candidates", response_model=MemoryRecord, status_code=201)
    def propose_memory(
        payload: MemoryCandidateCreate,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> MemoryRecord:
        if payload.writer_agent_id != actor_id:
            raise PolicyViolationError("memory writer must match X-Actor-ID")
        return get_container(request).memory.propose(tenant_id, payload)

    @router.post("/memories/{memory_id}/confirm", response_model=MemoryRecord)
    def confirm_memory(
        memory_id: str,
        payload: MemoryConfirm,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> MemoryRecord:
        if payload.reviewer_id != actor_id:
            raise PolicyViolationError("memory reviewer must match X-Actor-ID")
        return get_container(request).memory.confirm(tenant_id, memory_id, payload)

    @router.get("/memories/{memory_id}/events", response_model=list[MemoryEvent])
    def list_memory_events(
        memory_id: str, request: Request, tenant_id: TenantId
    ) -> list[MemoryEvent]:
        return list(get_container(request).memory.events(tenant_id, memory_id))

    @router.post("/memories/{memory_id}/dispute", response_model=MemoryRecord)
    def dispute_memory(
        memory_id: str,
        payload: MemoryDisposition,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> MemoryRecord:
        return get_container(request).memory.dispute(
            tenant_id, memory_id, payload, actor_id
        )

    @router.post("/memories/{memory_id}/supersede", response_model=MemoryRecord)
    def supersede_memory(
        memory_id: str,
        payload: MemorySupersede,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> MemoryRecord:
        if payload.reviewer_id != actor_id:
            raise PolicyViolationError("memory supersession reviewer must match Actor")
        return get_container(request).memory.supersede(tenant_id, memory_id, payload)

    @router.post("/memories/{memory_id}/tombstone", response_model=MemoryRecord)
    def tombstone_memory(
        memory_id: str,
        payload: MemoryDisposition,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> MemoryRecord:
        container = get_container(request)
        container.identity.require_human_authority(
            get_actor_principal(request),
            tenant_id,
            action="memory.controlled_deletion",
            step_up=True,
        )
        return container.memory.tombstone(tenant_id, memory_id, payload, actor_id)

    @router.post("/memories/{memory_id}/feedback", response_model=MemoryRecord)
    def record_memory_feedback(
        memory_id: str,
        payload: MemoryFeedback,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> MemoryRecord:
        return get_container(request).memory.feedback(
            tenant_id, memory_id, payload, actor_id
        )

    @router.post("/memory-reflections", response_model=MemoryReflectionRun, status_code=201)
    def run_memory_reflection(
        payload: MemoryReflectionRequest,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> MemoryReflectionRun:
        return get_container(request).memory.reflect(tenant_id, payload, actor_id)

    @router.get("/memory-reflections", response_model=list[MemoryReflectionRun])
    def list_memory_reflections(
        request: Request, tenant_id: TenantId
    ) -> list[MemoryReflectionRun]:
        return list(get_container(request).memory.reflections(tenant_id))

    @router.post("/memories/retention-sweep", response_model=list[MemoryRecord])
    def sweep_memory_retention(
        payload: MemoryRetentionSweep,
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
    ) -> list[MemoryRecord]:
        return list(
            get_container(request).memory.retention_sweep(
                tenant_id, payload, actor_id
            )
        )

    @router.get("/memory-metrics", response_model=MemoryUtilityMetrics)
    def get_memory_metrics(
        request: Request, tenant_id: TenantId
    ) -> MemoryUtilityMetrics:
        return get_container(request).memory.metrics(tenant_id)

    @router.get("/memories/search", response_model=MemorySearchResult)
    def search_memories(
        request: Request,
        tenant_id: TenantId,
        actor_id: ActorId,
        scope_id: Annotated[str | None, Query(max_length=200)] = None,
        query: Annotated[str | None, Query(max_length=500)] = None,
    ) -> MemorySearchResult:
        return get_container(request).memory.search(
            tenant_id,
            scope_id=scope_id,
            query=query,
            actor_id=actor_id,
        )

    @router.get("/memories/{memory_id}", response_model=MemoryRecord)
    def get_memory(
        memory_id: str, request: Request, tenant_id: TenantId
    ) -> MemoryRecord:
        return get_container(request).memory.get(tenant_id, memory_id)

    return router


def create_app(container: Container | None = None) -> FastAPI:
    resolved_container = container or build_container()
    app = FastAPI(
        title=resolved_container.settings.app_name,
        version=__version__,
        description=(
            "Deterministic control plane for solo-operated and regulated "
            "multi-agent software delivery."
        ),
    )
    project_prefixes = (
        "/v1/projects",
        "/v1/tasks",
        "/v1/harness-runs",
        "/v1/model-invocations",
        "/v1/graph-runs",
        "/v1/lifecycle-runs",
        "/v1/agent-instances",
        "/v1/artifact-bundles",
        "/v1/sandbox-runs",
        "/v1/build-runs",
        "/v1/test-runs",
        "/v1/releases",
        "/v1/release-targets",
        "/v1/acceptance-dossiers",
        "/v1/final-distributions",
        "/v1/optimization-candidates",
        "/v1/optimization-cycles",
        "/v1/optimization-deployments",
        "/v1/optimization-observations",
        "/v1/work-items",
        "/v1/workers",
        "/v1/outbox",
        "/v1/tool-execution",
    )

    @app.middleware("http")
    async def enforce_project_context(request: Request, call_next):
        if request.url.path.startswith(project_prefixes):
            project_id = request.headers.get("X-Project-ID")
            if project_id is None:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "X-Project-ID is required for project-scoped operations"},
                )
            try:
                with bind_project(project_id):
                    return await call_next(request)
            except DomainError as error:
                return JSONResponse(
                    status_code=_error_status(error),
                    content={"detail": str(error)},
                )
        return await call_next(request)
    app.state.container = resolved_container

    @app.middleware("http")
    async def refresh_durable_state(request: Request, call_next):
        try:
            resolved_container.store.refresh()
            public_paths = {
                "/v1/auth/solo-session",
                "/v1/roles",
                "/v1/agent-templates",
                "/v1/organization-coverage",
                "/v1/lifecycle",
                "/v1/lifecycle-stages",
                "/v1/tools",
                "/v1/models",
                "/v1/graphs",
                "/v1/sandbox-profiles",
            }
            if (
                resolved_container.identity.authentication_mode
                == AuthenticationMode.SIGNED_SESSIONS
                and request.url.path.startswith("/v1/")
                and request.url.path not in public_paths
            ):
                tenant_id = request.headers.get("X-Tenant-ID")
                if tenant_id is None or len(tenant_id) < 2:
                    raise AuthenticationError(
                        "X-Tenant-ID is required for authenticated API access"
                    )
                principal = resolved_container.identity.authenticate(
                    tenant_id,
                    authorization=request.headers.get("Authorization"),
                    development_actor_id=request.headers.get("X-Actor-ID"),
                )
                resolved_container.identity.authorize_request(
                    principal,
                    request.method,
                    request.url.path,
                )
                request.state.actor_principal = principal
        except DomainError as error:
            return JSONResponse(
                status_code=_error_status(error),
                content={"error": error.__class__.__name__, "detail": str(error)},
            )
        return await call_next(request)

    @app.exception_handler(DomainError)
    async def handle_domain_error(_: Request, error: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=_error_status(error),
            content={"error": error.__class__.__name__, "detail": str(error)},
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        integrity = resolved_container.store.verify_integrity()
        queue_integrity = resolved_container.queue.verify_integrity()
        sandbox_ready = (
            resolved_container.sandbox.available
            or not resolved_container.settings.sandbox_execution_enabled
        )
        healthy = (
            integrity["status"] == "ok"
            and queue_integrity["status"] == "ok"
            and sandbox_ready
        )
        return {
            "status": "ok" if healthy else "degraded",
            "version": __version__,
            "environment": resolved_container.settings.environment,
            "authentication": resolved_container.identity.authentication_mode.value,
            "operating_mode": resolved_container.identity.operating_mode.value,
            "model_execution": resolved_container.settings.model_execution_mode.value,
            "storage": resolved_container.store.durability_mode,
            "storage_integrity": integrity["status"],
            "artifacts": resolved_container.artifacts.durability_mode,
            "sandbox": resolved_container.sandbox.isolation_mode,
            "sandbox_ready": str(sandbox_ready).lower(),
            "queue": resolved_container.queue.durability_mode,
            "queue_integrity": queue_integrity["status"],
        }

    app.include_router(create_api_router())
    return app


app = create_app()
