from dataclasses import dataclass

from .artifacts import (
    ArtifactService,
    FilesystemArtifactBlobStore,
    InMemoryArtifactBlobStore,
)
from .completion import CompletionService
from .delivery_graph import DeliveryGraphService
from .domain import ModelExecutionMode
from .durable_store import SQLiteBackedStore
from .graph_gateway import DeterministicDeliveryGraphGateway, RoutedDeliveryGraphGateway
from .harness import HarnessService, PromptCompiler
from .identity import IdentityService
from .lifecycle import LifecycleService
from .lifecycle_automation import LifecycleAutomationService
from .model_gateway import (
    DeterministicIntakeGateway,
    HostMediatedModelGateway,
    ModelGateway,
    ModelInvocationService,
    RoutedModelGateway,
)
from .model_routing import ModelRoutingService
from .optimization import OptimizationAutomationService, OptimizationService
from .projects import ProjectService
from .reconciliation import ToolReconciliationService
from .release import ReleaseService
from .registry import load_registries
from .sandbox import SandboxService
from .services import (
    MemoryService,
    ModelRoutingFacade,
    RegistryService,
    TaskService,
    WorkflowCompositionFacade,
)
from .settings import PROJECT_ROOT, Settings
from .store import InMemoryStore
from .tool_gateway import ToolRegistry, build_core_tool_registry
from .work_queue import InMemoryWorkQueue, SQLiteWorkQueue, WorkQueueBackend
from .worker import QueueWorker
from .workflow_composition import WorkflowCompositionService


@dataclass(frozen=True)
class Container:
    settings: Settings
    store: InMemoryStore
    artifacts: ArtifactService
    sandbox: SandboxService
    identity: IdentityService
    projects: ProjectService
    tasks: TaskService
    registry: RegistryService
    memory: MemoryService
    routing: ModelRoutingFacade
    workflows: WorkflowCompositionFacade
    harness: HarnessService
    graph: DeliveryGraphService
    lifecycle: LifecycleService
    lifecycle_automation: LifecycleAutomationService
    optimization: OptimizationService
    optimization_automation: OptimizationAutomationService
    model_invocations: ModelInvocationService
    releases: ReleaseService
    completion: CompletionService
    tools: ToolRegistry
    reconciliation: ToolReconciliationService
    queue: WorkQueueBackend
    worker: QueueWorker


def build_container(
    settings: Settings | None = None,
    *,
    model_gateway: ModelGateway | None = None,
) -> Container:
    resolved_settings = settings or Settings()
    store = (
        SQLiteBackedStore(resolved_settings.state_database_path)
        if resolved_settings.state_database_path is not None
        else InMemoryStore()
    )
    queue: WorkQueueBackend = (
        SQLiteWorkQueue(resolved_settings.state_database_path)
        if resolved_settings.state_database_path is not None
        else InMemoryWorkQueue()
    )
    load_registries(
        store,
        roles_path=resolved_settings.roles_registry_path,
        lifecycle_path=resolved_settings.lifecycle_registry_path,
        agent_root=resolved_settings.agent_definitions_path,
        agent_skills_root=resolved_settings.agent_skills_path,
    )
    routing_service = ModelRoutingService(store)
    routing_service.bootstrap()
    workflow_compositions = WorkflowCompositionService(
        resolved_settings.workflow_composition_registry_path
    )
    artifact_root = resolved_settings.artifact_store_path
    workspace_root = resolved_settings.workspace_root_path
    sandbox_root = resolved_settings.sandbox_root_path
    deployment_root = resolved_settings.deployment_root_path
    if resolved_settings.state_database_path is not None:
        database_path = resolved_settings.state_database_path
        if artifact_root is None:
            artifact_root = database_path.with_name(f"{database_path.stem}.artifacts")
        if workspace_root is None:
            workspace_root = database_path.with_name(f"{database_path.stem}.workspaces")
        if sandbox_root is None:
            sandbox_root = database_path.with_name(f"{database_path.stem}.sandboxes")
        if deployment_root is None:
            deployment_root = database_path.with_name(f"{database_path.stem}.deployments")
    if (
        sandbox_root != resolved_settings.sandbox_root_path
        or deployment_root != resolved_settings.deployment_root_path
    ):
        resolved_settings = resolved_settings.model_copy(
            update={
                "sandbox_root_path": sandbox_root,
                "deployment_root_path": deployment_root,
            }
        )
    blob_store = (
        FilesystemArtifactBlobStore(artifact_root)
        if artifact_root is not None
        else InMemoryArtifactBlobStore()
    )
    artifacts = ArtifactService(
        store,
        blob_store,
        workspace_root=workspace_root,
        max_file_bytes=resolved_settings.max_artifact_file_bytes,
        max_bundle_bytes=resolved_settings.max_artifact_bundle_bytes,
    )
    projects = ProjectService(workspace_root)
    sandbox = SandboxService(resolved_settings, store, artifacts, queue)
    sandbox.recover()
    releases = ReleaseService(resolved_settings, store, artifacts)
    completion = CompletionService(store, artifacts)
    tools = build_core_tool_registry(
        resolved_settings.project_governance_path,
        store,
        artifacts,
        sandbox,
    )
    if model_gateway is not None:
        resolved_gateway = model_gateway
    elif resolved_settings.model_execution_mode == ModelExecutionMode.HOST_MEDIATED:
        resolved_gateway = HostMediatedModelGateway(store)
    else:
        resolved_gateway = RoutedModelGateway(
            {
                profile.id: DeterministicIntakeGateway()
                for profile in routing_service.models()
            }
        )
    harness = HarnessService(
        store,
        tools,
        resolved_gateway,
        PromptCompiler(PROJECT_ROOT, resolved_settings.project_governance_path, projects),
    )
    graph_gateway = RoutedDeliveryGraphGateway(
        {
            profile.id: DeterministicDeliveryGraphGateway()
            for profile in routing_service.models()
        }
    )
    graph = DeliveryGraphService(
        store,
        tools,
        routing_service,
        graph_gateway,
        PromptCompiler(PROJECT_ROOT, resolved_settings.project_governance_path, projects),
    )
    tasks = TaskService(store, routing_service, workflow_compositions, projects)
    registry = RegistryService(store)
    lifecycle = LifecycleService(store, resolved_settings.operating_mode)
    lifecycle_automation = LifecycleAutomationService(
        store,
        queue,
        tasks,
        registry,
        lifecycle,
        harness,
    )
    optimization = OptimizationService(store)
    optimization_automation = OptimizationAutomationService(
        store,
        tasks,
        registry,
        harness,
        optimization,
    )
    return Container(
        settings=resolved_settings,
        store=store,
        artifacts=artifacts,
        sandbox=sandbox,
        identity=IdentityService(resolved_settings, store),
        projects=projects,
        tasks=tasks,
        registry=registry,
        memory=MemoryService(store),
        routing=ModelRoutingFacade(routing_service),
        workflows=WorkflowCompositionFacade(workflow_compositions, routing_service),
        harness=harness,
        graph=graph,
        lifecycle=lifecycle,
        lifecycle_automation=lifecycle_automation,
        optimization=optimization,
        optimization_automation=optimization_automation,
        model_invocations=ModelInvocationService(store),
        releases=releases,
        completion=completion,
        tools=tools,
        reconciliation=ToolReconciliationService(store),
        queue=queue,
        worker=QueueWorker(
            queue,
            harness,
            graph,
            store.refresh,
            sandbox=sandbox,
            lifecycle_automation=lifecycle_automation,
        ),
    )
