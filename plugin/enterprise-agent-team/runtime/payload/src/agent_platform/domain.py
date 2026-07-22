from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class OperatingMode(StrEnum):
    SOLO_OPERATOR = "solo_operator"
    TEAM = "team"
    REGULATED = "regulated"


class AuthenticationMode(StrEnum):
    DEVELOPMENT_HEADERS = "development_headers"
    SIGNED_SESSIONS = "signed_sessions"


class ModelExecutionMode(StrEnum):
    DETERMINISTIC = "deterministic"
    HOST_MEDIATED = "host_mediated"


class ActorSubjectType(StrEnum):
    HUMAN = "human"
    AGENT = "agent"
    SERVICE = "service"


class IdentitySessionStatus(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"


class ArtifactKind(StrEnum):
    SOURCE_BUNDLE = "source_bundle"
    DOCUMENTATION = "documentation"
    TEST_EVIDENCE = "test_evidence"
    RELEASE_CANDIDATE = "release_candidate"
    OPERATIONAL_HANDOVER = "operational_handover"
    FINAL_ACCEPTANCE_DOSSIER = "final_acceptance_dossier"
    FINAL_DISTRIBUTION = "final_distribution"


class SandboxRunKind(StrEnum):
    BUILD = "build"
    TEST = "test"


class SandboxRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    CANCELLING = "cancelling"
    PASSED = "passed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"
    INFRASTRUCTURE_ERROR = "infrastructure_error"


class ReleaseStatus(StrEnum):
    CREATED = "created"
    WAITING_APPROVAL = "waiting_approval"
    APPROVED = "approved"
    RUNNING = "running"
    REJECTED = "rejected"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class ReleaseDecisionType(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class AcceptanceDomain(StrEnum):
    PRODUCT = "product"
    EXPERIENCE = "experience"
    ARCHITECTURE = "architecture"
    ENGINEERING = "engineering"
    DATA = "data"
    SECURITY = "security"
    AI = "ai"
    PERFORMANCE = "performance"
    COMPATIBILITY = "compatibility"
    OPERATIONS = "operations"
    RECOVERY = "recovery"
    COMPLIANCE = "compliance"
    USER_ACCEPTANCE = "user_acceptance"


class AcceptanceOutcome(StrEnum):
    PASSED = "passed"
    NOT_APPLICABLE = "not_applicable"
    EXCEPTION_ACCEPTED = "exception_accepted"
    FAILED = "failed"


class DefectSeverity(StrEnum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class DefectStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    RISK_ACCEPTED = "risk_accepted"


class AcceptanceDossierStatus(StrEnum):
    READY_FOR_DISTRIBUTION = "ready_for_distribution"
    WAITING_OWNER_ACCEPTANCE = "waiting_owner_acceptance"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class FinalAcceptanceDecisionType(StrEnum):
    ACCEPT = "accept"
    REJECT = "reject"


class TaskStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    REVIEWING = "reviewing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class AutonomyLevel(StrEnum):
    L0 = "L0"
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"
    CONTROLLED_L5 = "controlled-L5"


class DefenseLine(StrEnum):
    GOVERNANCE = "governance"
    FIRST = "first"
    SECOND = "second"
    THIRD = "third"


class AgentInstanceStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    RETIRED = "retired"


class MemoryScope(StrEnum):
    ORGANIZATION = "organization"
    USER_PREFERENCE = "user_preference"
    REGULATORY_CONTROL = "regulatory_control"
    INDEPENDENT_ASSURANCE = "independent_assurance"


class MemoryType(StrEnum):
    SEMANTIC = "semantic"
    EPISODIC = "episodic"
    PROCEDURAL = "procedural"
    PREFERENCE = "preference"
    CAPABILITY = "capability"
    PERFORMANCE = "performance"
    GOVERNANCE = "governance"
    NEGATIVE = "negative"
    TEMPORAL = "temporal"
    EVIDENCE_LINKED = "evidence_linked"


class MemoryContentClass(StrEnum):
    USER_PROFILE = "user_profile"
    DEVELOPMENT_PREFERENCE = "development_preference"
    USER_CAPABILITY = "user_capability"
    SYSTEM_RULE = "system_rule"
    DEIDENTIFIED_PROJECT_RETROSPECTIVE = "deidentified_project_retrospective"


class MemorySourceClass(StrEnum):
    HUMAN_APPROVED = "human_approved"
    SYSTEM_RECORD = "system_record"
    USER_VOLUNTEERED = "user_volunteered"
    TOOL_OBSERVED = "tool_observed"
    USER_CONFIRMED = "user_confirmed"
    REVIEWER_CONCLUSION = "reviewer_conclusion"
    AGENT_INFERRED = "agent_inferred"


class MemoryStatus(StrEnum):
    PROPOSED = "proposed"
    UNDER_REVIEW = "under_review"
    CONFIRMED = "confirmed"
    DISPUTED = "disputed"
    STALE = "stale"
    SUPERSEDED = "superseded"
    TOMBSTONED = "tombstoned"


class MemoryFeedbackOutcome(StrEnum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    HARMFUL = "harmful"


class MemoryReflectionStatus(StrEnum):
    DATA = "data"
    EMPTY = "empty"


class Sensitivity(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class HarnessRunStatus(StrEnum):
    RUNNING = "running"
    WAITING_MODEL = "waiting_model"
    COMPLETED = "completed"
    STOPPED = "stopped"
    FAILED = "failed"


class HarnessActionType(StrEnum):
    TOOL_CALL = "tool_call"
    COMPLETE = "complete"
    ESCALATE = "escalate"


class HarnessStopReason(StrEnum):
    COMPLETED = "completed"
    MAX_ITERATIONS = "max_iterations"
    MAX_DURATION = "max_duration"
    MAX_COST = "max_cost"
    NO_PROGRESS = "no_progress"
    MODEL_ESCALATION = "model_escalation"
    POLICY_VIOLATION = "policy_violation"
    EXECUTION_ERROR = "execution_error"


class ToolRiskLevel(StrEnum):
    R0 = "R0"
    R1 = "R1"
    R2 = "R2"
    R3 = "R3"
    R4 = "R4"


class ToolExecutionStatus(StrEnum):
    STARTED = "started"
    COMPLETED = "completed"
    FAILED = "failed"
    REQUIRES_RECONCILIATION = "requires_reconciliation"
    RETRY_AUTHORIZED = "retry_authorized"
    RECONCILED_NO_EFFECT = "reconciled_no_effect"


class ToolReconciliationDecision(StrEnum):
    CONFIRM_COMPLETED = "confirm_completed"
    CONFIRM_NO_EFFECT = "confirm_no_effect"
    AUTHORIZE_RETRY = "authorize_retry"


class IntentType(StrEnum):
    CONVERSATION = "conversation"
    ARCHITECTURE = "architecture"
    COMPLEX_PROJECT = "complex_project"
    CODE_GENERATION = "code_generation"
    CODE_REVIEW = "code_review"
    TESTING = "testing"
    SECURITY_REVIEW = "security_review"
    DOCUMENTATION = "documentation"
    DATA_ANALYSIS = "data_analysis"
    UNKNOWN = "unknown"


class ModelCapability(StrEnum):
    CONVERSATION = "conversation"
    REASONING = "reasoning"
    ARCHITECTURE = "architecture"
    CODING = "coding"
    REVIEW = "review"
    SECURITY = "security"
    TESTING = "testing"
    DOCUMENTATION = "documentation"
    DATA_ANALYSIS = "data_analysis"


class GraphRunStatus(StrEnum):
    RUNNING = "running"
    PAUSED = "paused"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class GraphNodeName(StrEnum):
    PLANNER = "planner"
    WORKER = "worker"
    REVIEWER = "reviewer"
    APPROVAL = "approval"
    FINALIZE = "finalize"
    END = "end"


class ReviewDecision(StrEnum):
    PASS = "pass"
    REVISE = "revise"
    ESCALATE = "escalate"


class ApprovalDecision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class WorkItemType(StrEnum):
    HARNESS_RUN = "harness_run"
    GRAPH_RUN = "graph_run"
    GRAPH_RESUME = "graph_resume"
    MEMORY_REFLECTION = "memory_reflection"
    EVALUATION = "evaluation"
    SANDBOX_RUN = "sandbox_run"
    LIFECYCLE_WORKSTREAM = "lifecycle_workstream"


class OptimizationTargetType(StrEnum):
    PROMPT = "prompt"
    SKILL = "skill"
    GRAPH = "graph"
    ROUTING_POLICY = "routing_policy"
    TOOL_DESCRIPTION = "tool_description"
    CONTEXT_POLICY = "context_policy"
    RETRY_POLICY = "retry_policy"
    EVALUATION_RUBRIC = "evaluation_rubric"


class OptimizationCandidateStatus(StrEnum):
    EVALUATING = "evaluating"
    AWAITING_APPROVAL = "awaiting_approval"
    PROMOTED = "promoted"
    REJECTED = "rejected"
    ROLLED_BACK = "rolled_back"


class OptimizationEvaluationStage(StrEnum):
    OFFLINE_REPLAY = "offline_replay"
    DETERMINISTIC_CHECKS = "deterministic_checks"
    INDEPENDENT_GRADER = "independent_grader"
    HOLDOUT_EVALUATION = "holdout_evaluation"
    SECURITY_RED_TEAM = "security_red_team"
    SHADOW = "shadow"
    CANARY = "canary"


class OptimizationDecision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class OptimizationDeploymentStatus(StrEnum):
    ACTIVE = "active"
    ROLLED_BACK = "rolled_back"


class OptimizationFailureSourceType(StrEnum):
    HARNESS = "harness"
    GRAPH = "graph"
    LIFECYCLE = "lifecycle"


class WorkItemStatus(StrEnum):
    QUEUED = "queued"
    LEASED = "leased"
    RETRY_WAIT = "retry_wait"
    COMPLETED = "completed"
    DEAD_LETTER = "dead_letter"
    CANCELLED = "cancelled"


class OutboxStatus(StrEnum):
    PENDING = "pending"
    LEASED = "leased"
    PUBLISHED = "published"


class LifecycleRunStatus(StrEnum):
    RUNNING = "running"
    WAITING_GATE = "waiting_gate"
    REWORK = "rework"
    OPERATIONAL = "operational"
    STOPPED = "stopped"


class LifecycleStageStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    WAITING_JOIN = "waiting_join"
    WAITING_GATE = "waiting_gate"
    APPROVED = "approved"
    REJECTED = "rejected"
    REWORK_REQUIRED = "rework_required"


class LifecycleWorkstreamStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    BLOCKED = "blocked"


class LifecycleWorkstreamExecutionStatus(StrEnum):
    UNASSIGNED = "unassigned"
    QUEUED = "queued"
    RUNNING = "running"
    WAITING_MODEL = "waiting_model"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    STALE = "stale"


class GateSignatureDecision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"
    REQUIRE_REWORK = "require_rework"


class ModelProfile(FrozenModel):
    id: str = Field(min_length=3, max_length=120, pattern=r"^[a-z0-9][a-z0-9._-]+$")
    display_name: str = Field(min_length=2, max_length=160)
    version: str = Field(min_length=1, max_length=80)
    capabilities: tuple[ModelCapability, ...] = Field(min_length=1)
    active: bool = True
    description: str = Field(min_length=10, max_length=1000)

    @field_validator("capabilities")
    @classmethod
    def reject_capability_duplicates(
        cls, values: tuple[ModelCapability, ...]
    ) -> tuple[ModelCapability, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate model capabilities are not allowed")
        return values


class ModelRouteRule(FrozenModel):
    intent_type: IntentType
    model_id: str = Field(min_length=3, max_length=120)
    fallback_model_id: str | None = Field(default=None, max_length=120)
    min_confidence: float = Field(default=0.6, ge=0, le=1)
    active: bool = True


class ModelRoutingPolicy(FrozenModel):
    tenant_id: str = Field(min_length=2, max_length=120)
    version: int = Field(default=1, ge=1)
    default_model_id: str = Field(min_length=3, max_length=120)
    rules: tuple[ModelRouteRule, ...] = ()
    classifier_version: str = Field(default="intent-rule-classifier-v1", min_length=1)
    updated_by: str = Field(min_length=3, max_length=160)
    updated_at: datetime = Field(default_factory=utc_now)

    @field_validator("rules")
    @classmethod
    def reject_duplicate_intents(
        cls, values: tuple[ModelRouteRule, ...]
    ) -> tuple[ModelRouteRule, ...]:
        intents = [rule.intent_type for rule in values if rule.active]
        if len(intents) != len(set(intents)):
            raise ValueError("only one active model route is allowed per intent")
        return values


class ModelRoutingUpdate(FrozenModel):
    default_model_id: str = Field(min_length=3, max_length=120)
    rules: tuple[ModelRouteRule, ...] = ()


class IntentClassification(FrozenModel):
    intent_type: IntentType
    confidence: float = Field(ge=0, le=1)
    signals: tuple[str, ...] = ()
    ambiguous_with: tuple[IntentType, ...] = ()
    classifier_version: str = Field(min_length=1, max_length=80)


class RoutingDecision(FrozenModel):
    tenant_id: str
    intent: IntentClassification
    selected_model_id: str
    selection_mode: str = Field(pattern=r"^(primary|fallback|default)$")
    policy_version: int = Field(ge=1)
    rule_intent: IntentType
    reason: str = Field(min_length=3, max_length=1000)


class WorkflowFrameworkType(StrEnum):
    ROUTER = "router"
    DETERMINISTIC_WORKFLOW = "deterministic-workflow"
    HARNESS_LOOP = "harness-loop"
    DELIVERY_GRAPH = "delivery-graph"
    SUPERVISOR_WORKER = "supervisor-worker"
    FANOUT_JOIN = "fanout-join"
    INDEPENDENT_REVIEW_LOOP = "independent-review-loop"
    LIFECYCLE_ORCHESTRATION = "lifecycle-orchestration"
    RELEASE_CANARY_ROLLBACK = "release-canary-rollback"
    EVALUATOR_OPTIMIZER = "evaluator-optimizer"
    RAG_PIPELINE = "rag-pipeline"
    GUARDRAIL_HOOKS = "guardrail-hooks"
    HUMAN_APPROVAL = "human-approval"


class WorkflowFrameworkStatus(StrEnum):
    ACTIVE = "active"
    EXTENSION_CANDIDATE = "extension-candidate"
    NOT_RECOMMENDED = "not-recommended"


class WorkflowCompositionComponent(FrozenModel):
    id: str = Field(min_length=3, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]+$")
    framework_type: WorkflowFrameworkType
    nesting_level: int = Field(ge=0, le=12)
    parent_component_id: str | None = Field(default=None, min_length=3, max_length=120)
    runtime_status: WorkflowFrameworkStatus
    purpose: str = Field(min_length=10, max_length=2000)

    @model_validator(mode="after")
    def validate_parent_boundary(self) -> "WorkflowCompositionComponent":
        if (self.nesting_level == 0) != (self.parent_component_id is None):
            raise ValueError(
                "root workflow components must have nesting_level 0 and no parent"
            )
        return self


class WorkflowFrameworkAdvice(FrozenModel):
    framework: str = Field(min_length=3, max_length=160)
    status: WorkflowFrameworkStatus
    role: str = Field(min_length=3, max_length=500)
    guidance: str = Field(min_length=10, max_length=2000)


class WorkflowDecisionRule(FrozenModel):
    id: str = Field(min_length=3, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]+$")
    condition: str = Field(min_length=10, max_length=1000)
    decision: str = Field(min_length=10, max_length=1500)
    rationale: str = Field(min_length=10, max_length=1500)


class WorkflowStagePlan(FrozenModel):
    sequence: int = Field(ge=1, le=100)
    stage: str = Field(min_length=2, max_length=160)
    component_ids: tuple[str, ...] = Field(min_length=1, max_length=20)
    work: str = Field(min_length=10, max_length=2000)
    handoff: str = Field(min_length=10, max_length=1500)
    gate: str = Field(min_length=10, max_length=1500)


class WorkflowComposition(FrozenModel):
    id: str = Field(min_length=3, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]+$")
    version: str = Field(min_length=1, max_length=80)
    display_name: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=2000)
    target_intents: tuple[IntentType, ...] = Field(min_length=1)
    selection_signals: tuple[str, ...] = Field(min_length=1, max_length=40)
    use_when: str = Field(min_length=10, max_length=2000)
    avoid_when: str = Field(min_length=10, max_length=2000)
    execution_outline: tuple[str, ...] = Field(min_length=2, max_length=20)
    evidence_requirements: tuple[str, ...] = Field(min_length=1, max_length=30)
    independent_review_required: bool
    lifecycle_required: bool
    components: tuple[WorkflowCompositionComponent, ...] = Field(min_length=2, max_length=40)
    framework_advice: tuple[WorkflowFrameworkAdvice, ...] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_component_topology(self) -> "WorkflowComposition":
        component_ids = [component.id for component in self.components]
        if len(component_ids) != len(set(component_ids)):
            raise ValueError("workflow composition component IDs must be unique")
        by_id = {component.id: component for component in self.components}
        roots = [component for component in self.components if component.nesting_level == 0]
        if len(roots) != 1:
            raise ValueError("workflow composition requires exactly one root component")
        for component in self.components:
            if component.parent_component_id is None:
                continue
            parent = by_id.get(component.parent_component_id)
            if parent is None:
                raise ValueError(
                    f"workflow component parent is missing: {component.parent_component_id}"
                )
            if parent.nesting_level + 1 != component.nesting_level:
                raise ValueError("workflow component nesting must increase exactly one level")
        return self


class WorkflowCompositionCatalog(FrozenModel):
    schema_version: str = Field(min_length=1, max_length=80)
    catalog_id: str = Field(min_length=3, max_length=120)
    catalog_version: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=10, max_length=2000)
    compositions: tuple[WorkflowComposition, ...] = Field(min_length=1, max_length=40)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class WorkflowRecommendationRequest(FrozenModel):
    objective: str = Field(min_length=3, max_length=4000)
    preferred_composition_id: str | None = Field(default=None, max_length=120)
    autonomy_level: AutonomyLevel = AutonomyLevel.L2
    requested_role_id: str = Field(default="project-intake", min_length=3, max_length=120)


class WorkflowRecommendation(FrozenModel):
    composition: WorkflowComposition
    selection_mode: str = Field(pattern=r"^(automatic|explicit|internal)$")
    intent_type: IntentType
    intent_confidence: float = Field(ge=0, le=1)
    intent_signals: tuple[str, ...] = ()
    selection_reasons: tuple[str, ...] = Field(min_length=1, max_length=12)
    nesting_order: tuple[str, ...] = Field(min_length=2, max_length=40)
    decision_rules: tuple[WorkflowDecisionRule, ...] = Field(min_length=1, max_length=30)
    stage_plan: tuple[WorkflowStagePlan, ...] = Field(min_length=1, max_length=100)
    rejected_alternatives: tuple[str, ...] = Field(min_length=1, max_length=30)
    adoption_prerequisites: tuple[str, ...] = Field(min_length=1, max_length=30)
    catalog_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ModelRoutingEvent(FrozenModel):
    id: str
    tenant_id: str
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=120)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class GraphDefinition(FrozenModel):
    id: str = Field(min_length=3, max_length=120)
    version: str = Field(min_length=1, max_length=80)
    nodes: tuple[GraphNodeName, ...]
    edges: dict[str, tuple[str, ...]]
    max_revisions: int = Field(default=2, ge=0, le=10)


class DeliveryGraphState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objective: str
    plan: dict[str, Any] | None = None
    plan_artifact_ref: str | None = None
    artifacts: tuple[str, ...] = ()
    work_result: dict[str, Any] | None = None
    work_artifact_ref: str | None = None
    review_decision: ReviewDecision | None = None
    review_issues: tuple[str, ...] = ()
    revision_count: int = Field(default=0, ge=0, le=10)
    max_revisions: int = Field(default=2, ge=0, le=10)
    final_output: dict[str, Any] | None = None
    approval_reason: str | None = None


class GraphRunCreate(FrozenModel):
    task_id: str = Field(min_length=3, max_length=160)
    max_revisions: int = Field(default=2, ge=0, le=10)
    max_nodes_per_attempt: int = Field(default=20, ge=1, le=100)
    execution_key: str | None = Field(default=None, min_length=8, max_length=200)


class GraphResume(FrozenModel):
    max_nodes_per_attempt: int = Field(default=20, ge=1, le=100)
    execution_key: str | None = Field(default=None, min_length=8, max_length=200)


class GraphApproval(FrozenModel):
    decision: ApprovalDecision
    reason: str = Field(min_length=3, max_length=2000)
    approver_id: str = Field(min_length=3, max_length=160)


class GraphRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    task_id: str
    graph_id: str
    graph_version: str
    execution_key: str | None = None
    last_resume_execution_key: str | None = None
    resume_execution_keys: tuple[str, ...] = ()
    status: GraphRunStatus = GraphRunStatus.RUNNING
    current_node: GraphNodeName = GraphNodeName.PLANNER
    state: DeliveryGraphState
    agent_instance_ids: dict[str, str]
    node_models: dict[str, str]
    node_route_evidence: dict[str, dict[str, Any]] = Field(default_factory=dict)
    current_checkpoint_id: str | None = None
    executed_nodes: int = Field(default=0, ge=0)
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    finished_at: datetime | None = None


class GraphEvent(FrozenModel):
    id: str
    graph_run_id: str
    task_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=120)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class GraphCheckpoint(FrozenModel):
    id: str
    graph_run_id: str
    task_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    graph_version: str
    node_name: GraphNodeName
    state: DeliveryGraphState
    state_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_at: datetime = Field(default_factory=utc_now)


class GraphNodeExecution(FrozenModel):
    id: str
    graph_run_id: str
    task_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    node_name: GraphNodeName
    attempt: int = Field(ge=1)
    agent_instance_id: str
    agent_template_id: str
    role_id: str
    model_id: str
    prompt_version: str
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    action_index: int | None = Field(default=None, ge=1)
    tool_execution_key: str | None = Field(default=None, min_length=8, max_length=240)
    tool_id: str
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    output: dict[str, Any]
    output_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_at: datetime = Field(default_factory=utc_now)


class SandboxProfile(FrozenModel):
    id: str = Field(min_length=3, max_length=120, pattern=r"^[a-z0-9][a-z0-9._-]+$")
    version: str = Field(min_length=1, max_length=80)
    kind: SandboxRunKind
    command: tuple[str, ...] = Field(min_length=1, max_length=20)
    timeout_seconds: int = Field(ge=1, le=3600)
    max_output_bytes: int = Field(ge=1024, le=10_000_000)
    max_processes: int = Field(ge=1, le=64)
    network_access: bool = False
    description: str = Field(min_length=10, max_length=1000)


class SandboxRunCreate(FrozenModel):
    bundle_id: str = Field(min_length=8, max_length=160)
    profile_id: str = Field(min_length=3, max_length=120)
    timeout_seconds: int | None = Field(default=None, ge=1, le=3600)
    execution_key: str | None = Field(default=None, min_length=8, max_length=200)


class BuildRunCreate(FrozenModel):
    bundle_id: str = Field(min_length=8, max_length=160)
    timeout_seconds: int | None = Field(default=None, ge=1, le=3600)
    execution_key: str | None = Field(default=None, min_length=8, max_length=200)


class TestRunCreate(FrozenModel):
    bundle_id: str = Field(min_length=8, max_length=160)
    timeout_seconds: int | None = Field(default=None, ge=1, le=3600)
    execution_key: str | None = Field(default=None, min_length=8, max_length=200)


class SandboxRunCancel(FrozenModel):
    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("cancellation reason must contain at least 3 characters")
        return normalized


class SandboxRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    task_id: str
    bundle_id: str
    source_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    kind: SandboxRunKind
    profile_id: str
    profile_version: str
    command: tuple[str, ...] = Field(min_length=1, max_length=20)
    timeout_seconds: int = Field(ge=1, le=3600)
    max_output_bytes: int = Field(ge=1024, le=10_000_000)
    max_processes: int = Field(ge=1, le=64)
    execution_key: str | None = Field(default=None, min_length=8, max_length=200)
    work_item_id: str | None = Field(default=None, max_length=200)
    status: SandboxRunStatus = SandboxRunStatus.QUEUED
    attempt: int = Field(default=0, ge=0, le=100)
    worker_id: str | None = Field(default=None, max_length=160)
    exit_code: int | None = None
    termination_reason: str | None = Field(default=None, max_length=1000)
    stdout_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    stderr_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    stdout_bytes: int = Field(default=0, ge=0, le=10_000_000)
    stderr_bytes: int = Field(default=0, ge=0, le=10_000_000)
    stdout_excerpt: str = Field(default="", max_length=8000)
    stderr_excerpt: str = Field(default="", max_length=8000)
    evidence_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    network_disabled: bool = True
    filesystem_isolated: bool = True
    command_restricted: bool = True
    environment_sanitized: bool = True
    sandbox_workspace_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    cleanup_completed: bool = False
    requested_by: str = Field(min_length=3, max_length=160)
    cancellation_requested_by: str | None = Field(default=None, max_length=160)
    cancellation_reason: str | None = Field(default=None, max_length=1000)
    heartbeat_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    cleaned_at: datetime | None = None
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_sandbox_run_state(self) -> "SandboxRun":
        terminal = {
            SandboxRunStatus.PASSED,
            SandboxRunStatus.FAILED,
            SandboxRunStatus.TIMED_OUT,
            SandboxRunStatus.CANCELLED,
            SandboxRunStatus.INFRASTRUCTURE_ERROR,
        }
        for field_name in ("created_at", "updated_at"):
            if getattr(self, field_name).tzinfo is None:
                raise ValueError(f"{field_name} must include a timezone")
        for field_name in ("heartbeat_at", "started_at", "finished_at", "cleaned_at"):
            value = getattr(self, field_name)
            if value is not None and value.tzinfo is None:
                raise ValueError(f"{field_name} must include a timezone")
        if self.status in {SandboxRunStatus.RUNNING, SandboxRunStatus.CANCELLING}:
            if self.started_at is None or self.worker_id is None or self.attempt < 1:
                raise ValueError("active sandbox runs require start, worker, and attempt evidence")
        if self.status in terminal and self.finished_at is None:
            raise ValueError("terminal sandbox runs require finished_at")
        if self.status not in terminal and self.finished_at is not None:
            raise ValueError("non-terminal sandbox runs cannot have finished_at")
        if self.status == SandboxRunStatus.PASSED and self.exit_code != 0:
            raise ValueError("passed sandbox runs require exit_code 0")
        if self.cleanup_completed != (self.cleaned_at is not None):
            raise ValueError("sandbox cleanup status and timestamp must agree")
        if self.stdout_bytes + self.stderr_bytes > self.max_output_bytes:
            raise ValueError("sandbox output exceeds the configured total limit")
        return self


class SandboxRunEvent(FrozenModel):
    id: str
    sandbox_run_id: str
    bundle_id: str
    task_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=120)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class WorkItemCreate(FrozenModel):
    project_id: str = Field(min_length=3, max_length=160)
    work_type: WorkItemType
    aggregate_id: str = Field(min_length=3, max_length=200)
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str = Field(min_length=8, max_length=200)
    max_attempts: int = Field(default=3, ge=1, le=20)
    available_at: datetime | None = None

    @field_validator("available_at")
    @classmethod
    def require_aware_available_at(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("available_at must include a timezone")
        return value


class WorkItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    work_type: WorkItemType
    aggregate_id: str
    payload: dict[str, Any]
    idempotency_key: str
    status: WorkItemStatus = WorkItemStatus.QUEUED
    attempt: int = Field(default=0, ge=0)
    max_attempts: int = Field(default=3, ge=1, le=20)
    available_at: datetime = Field(default_factory=utc_now)
    lease_owner: str | None = None
    lease_token: str | None = None
    lease_expires_at: datetime | None = None
    last_error: str | None = Field(default=None, max_length=4000)
    result_refs: tuple[str, ...] = ()
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None

    @model_validator(mode="after")
    def validate_queue_state(self) -> "WorkItem":
        for field_name in ("available_at", "created_at", "updated_at"):
            if getattr(self, field_name).tzinfo is None:
                raise ValueError(f"{field_name} must include a timezone")
        for field_name in ("lease_expires_at", "completed_at"):
            value = getattr(self, field_name)
            if value is not None and value.tzinfo is None:
                raise ValueError(f"{field_name} must include a timezone")
        if self.attempt > self.max_attempts:
            raise ValueError("attempt cannot exceed max_attempts")
        lease_fields = (self.lease_owner, self.lease_token, self.lease_expires_at)
        if self.status == WorkItemStatus.LEASED:
            if any(value is None for value in lease_fields):
                raise ValueError("leased work requires owner, token, and expiry")
        elif any(value is not None for value in lease_fields):
            raise ValueError("non-leased work cannot retain lease credentials")
        if self.status == WorkItemStatus.COMPLETED:
            if self.completed_at is None or not self.result_refs:
                raise ValueError("completed work requires completion time and result refs")
        elif self.completed_at is not None:
            raise ValueError("only completed work can have completed_at")
        return self


class WorkClaim(FrozenModel):
    worker_id: str = Field(min_length=3, max_length=160)
    supported_types: tuple[WorkItemType, ...] = Field(min_length=1)
    lease_seconds: int = Field(default=60, ge=5, le=3600)

    @field_validator("supported_types")
    @classmethod
    def reject_duplicate_work_types(
        cls, values: tuple[WorkItemType, ...]
    ) -> tuple[WorkItemType, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate supported work types are not allowed")
        return values


class WorkHeartbeat(FrozenModel):
    worker_id: str = Field(min_length=3, max_length=160)
    lease_token: str = Field(min_length=8, max_length=200)
    extend_seconds: int = Field(default=60, ge=5, le=3600)


class WorkComplete(FrozenModel):
    worker_id: str = Field(min_length=3, max_length=160)
    lease_token: str = Field(min_length=8, max_length=200)
    result_refs: tuple[str, ...] = Field(min_length=1)


class WorkFail(FrozenModel):
    worker_id: str = Field(min_length=3, max_length=160)
    lease_token: str = Field(min_length=8, max_length=200)
    error: str = Field(min_length=3, max_length=4000)
    retryable: bool = True
    retry_delay_seconds: int = Field(default=30, ge=0, le=86400)


class OutboxMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    aggregate_type: str
    aggregate_id: str
    event_type: str
    payload: dict[str, Any]
    status: OutboxStatus = OutboxStatus.PENDING
    delivery_attempt: int = Field(default=0, ge=0)
    lease_owner: str | None = None
    lease_token: str | None = None
    lease_expires_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)
    published_at: datetime | None = None

    @model_validator(mode="after")
    def validate_delivery_state(self) -> "OutboxMessage":
        if self.created_at.tzinfo is None:
            raise ValueError("created_at must include a timezone")
        for field_name in ("lease_expires_at", "published_at"):
            value = getattr(self, field_name)
            if value is not None and value.tzinfo is None:
                raise ValueError(f"{field_name} must include a timezone")
        lease_fields = (self.lease_owner, self.lease_token, self.lease_expires_at)
        if self.status == OutboxStatus.LEASED:
            if any(value is None for value in lease_fields):
                raise ValueError("leased outbox message requires owner, token, and expiry")
        elif any(value is not None for value in lease_fields):
            raise ValueError("non-leased outbox message cannot retain lease credentials")
        if self.status == OutboxStatus.PUBLISHED:
            if self.published_at is None:
                raise ValueError("published outbox message requires published_at")
        elif self.published_at is not None:
            raise ValueError("only published outbox messages can have published_at")
        return self


class OutboxClaim(FrozenModel):
    publisher_id: str = Field(min_length=3, max_length=160)
    limit: int = Field(default=20, ge=1, le=100)
    lease_seconds: int = Field(default=60, ge=5, le=3600)


class OutboxClaimResult(FrozenModel):
    items: tuple[OutboxMessage, ...]
    count: int = Field(ge=0)


class OutboxAck(FrozenModel):
    publisher_id: str = Field(min_length=3, max_length=160)
    lease_token: str = Field(min_length=8, max_length=200)


class HarnessWorkPayload(FrozenModel):
    task_id: str = Field(min_length=3, max_length=160)
    agent_instance_id: str = Field(min_length=3, max_length=160)


class GraphWorkPayload(FrozenModel):
    task_id: str = Field(min_length=3, max_length=160)
    max_revisions: int = Field(default=2, ge=0, le=10)
    max_nodes_per_attempt: int = Field(default=20, ge=1, le=100)


class GraphResumeWorkPayload(FrozenModel):
    run_id: str = Field(min_length=3, max_length=160)
    max_nodes_per_attempt: int = Field(default=20, ge=1, le=100)


class SandboxWorkPayload(FrozenModel):
    run_id: str = Field(min_length=3, max_length=160)


class LifecycleWorkstreamWorkPayload(FrozenModel):
    lifecycle_run_id: str = Field(min_length=3, max_length=160)
    stage_code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    stage_revision: int = Field(ge=1)
    workstream_id: str = Field(pattern=r"^(0[0-9]|1[0-4])-ws-[0-9]{2}$")
    assigned_role_id: str = Field(min_length=3, max_length=120)
    task_id: str = Field(min_length=3, max_length=160)
    agent_instance_id: str = Field(min_length=3, max_length=160)
    execution_attempt: int = Field(ge=1, le=20)


class WorkerRunRequest(FrozenModel):
    worker_id: str = Field(min_length=3, max_length=160)
    lease_seconds: int = Field(default=120, ge=5, le=3600)
    retry_delay_seconds: int = Field(default=30, ge=0, le=86400)
    supported_types: tuple[WorkItemType, ...] = ()

    @field_validator("supported_types")
    @classmethod
    def reject_worker_type_duplicates(
        cls, values: tuple[WorkItemType, ...]
    ) -> tuple[WorkItemType, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate worker supported types are not allowed")
        return values


class WorkerRunResult(FrozenModel):
    worker_id: str
    claimed: bool
    work_item_id: str | None = None
    work_type: WorkItemType | None = None
    status: WorkItemStatus | None = None
    result_refs: tuple[str, ...] = ()
    error: str | None = None


class ActorPrincipal(FrozenModel):
    actor_id: str = Field(min_length=3, max_length=160)
    tenant_id: str = Field(min_length=2, max_length=120)
    subject_type: ActorSubjectType
    roles: tuple[str, ...] = ()
    session_id: str | None = Field(default=None, max_length=160)
    auth_method: str = Field(min_length=3, max_length=80)
    issued_at: datetime
    authenticated_at: datetime
    expires_at: datetime | None = None

    @field_validator("roles")
    @classmethod
    def validate_roles(cls, roles: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(role.strip() for role in roles)
        if any(not role or len(role) > 120 for role in normalized):
            raise ValueError("identity roles must be non-empty and bounded")
        if len(set(normalized)) != len(normalized):
            raise ValueError("identity roles must be unique")
        return normalized

    @model_validator(mode="after")
    def validate_principal_times(self) -> "ActorPrincipal":
        for field_name in ("issued_at", "authenticated_at", "expires_at"):
            value = getattr(self, field_name)
            if value is not None and value.tzinfo is None:
                raise ValueError(f"{field_name} must include a timezone")
        if self.authenticated_at < self.issued_at:
            raise ValueError("authenticated_at cannot precede issued_at")
        if self.expires_at is not None and self.expires_at <= self.issued_at:
            raise ValueError("expires_at must follow issued_at")
        return self


class IdentitySession(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=8, max_length=160)
    tenant_id: str = Field(min_length=2, max_length=120)
    actor_id: str = Field(min_length=3, max_length=160)
    subject_type: ActorSubjectType
    roles: tuple[str, ...] = ()
    auth_method: str = Field(min_length=3, max_length=80)
    token_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    status: IdentitySessionStatus = IdentitySessionStatus.ACTIVE
    issued_at: datetime
    authenticated_at: datetime
    expires_at: datetime
    version: int = Field(default=1, ge=1)
    revoked_at: datetime | None = None
    revoked_by: str | None = Field(default=None, max_length=160)
    revocation_reason: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_session_state(self) -> "IdentitySession":
        principal = ActorPrincipal(
            actor_id=self.actor_id,
            tenant_id=self.tenant_id,
            subject_type=self.subject_type,
            roles=self.roles,
            session_id=self.id,
            auth_method=self.auth_method,
            issued_at=self.issued_at,
            authenticated_at=self.authenticated_at,
            expires_at=self.expires_at,
        )
        del principal
        revocation_fields = (
            self.revoked_at,
            self.revoked_by,
            self.revocation_reason,
        )
        if self.status == IdentitySessionStatus.REVOKED:
            if any(value is None for value in revocation_fields):
                raise ValueError("revoked session requires time, actor, and reason")
        elif any(value is not None for value in revocation_fields):
            raise ValueError("active session cannot retain revocation fields")
        return self

    def principal(self) -> ActorPrincipal:
        return ActorPrincipal(
            actor_id=self.actor_id,
            tenant_id=self.tenant_id,
            subject_type=self.subject_type,
            roles=self.roles,
            session_id=self.id,
            auth_method=self.auth_method,
            issued_at=self.issued_at,
            authenticated_at=self.authenticated_at,
            expires_at=self.expires_at,
        )


class IdentityAuditEvent(FrozenModel):
    id: str
    tenant_id: str = Field(min_length=2, max_length=120)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=120)
    issuer_actor_id: str = Field(min_length=3, max_length=160)
    subject_actor_id: str = Field(min_length=3, max_length=160)
    subject_type: ActorSubjectType
    session_id: str = Field(min_length=8, max_length=160)
    roles: tuple[str, ...] = ()
    token_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expires_at: datetime
    reason: str = Field(min_length=3, max_length=1000)
    created_at: datetime = Field(default_factory=utc_now)


class SoloSessionIssueRequest(FrozenModel):
    purpose: str = Field(default="Operate the personal AI development team", min_length=3, max_length=500)

    @field_validator("purpose")
    @classmethod
    def validate_purpose(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("session purpose must contain at least 3 characters")
        return normalized


class MachineSessionIssueRequest(FrozenModel):
    actor_id: str = Field(min_length=3, max_length=160)
    subject_type: ActorSubjectType
    roles: tuple[str, ...] = Field(min_length=1, max_length=30)
    ttl_seconds: int = Field(default=900, ge=60, le=86400)
    purpose: str = Field(min_length=3, max_length=500)

    @field_validator("actor_id")
    @classmethod
    def validate_actor_id(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("machine actor id must contain at least 3 characters")
        return normalized

    @field_validator("roles")
    @classmethod
    def validate_roles(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(role.strip() for role in value)
        if any(not role or len(role) > 120 for role in normalized):
            raise ValueError("machine roles must be non-empty and bounded")
        if len(set(normalized)) != len(normalized):
            raise ValueError("machine session roles must be unique")
        return normalized

    @field_validator("purpose")
    @classmethod
    def validate_purpose(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("machine session purpose must contain at least 3 characters")
        return normalized

    @model_validator(mode="after")
    def validate_machine_subject(self) -> "MachineSessionIssueRequest":
        if self.subject_type == ActorSubjectType.HUMAN:
            raise ValueError("machine session cannot issue a human identity")
        return self


class SessionRevokeRequest(FrozenModel):
    reason: str = Field(min_length=10, max_length=1000)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 10:
            raise ValueError("revocation reason must contain at least 10 characters")
        return normalized


class SessionTokenResponse(FrozenModel):
    access_token: str = Field(min_length=40)
    token_type: str = "Bearer"
    session_id: str
    expires_at: datetime
    principal: ActorPrincipal


class ArtifactFileCreate(FrozenModel):
    path: str = Field(min_length=1, max_length=240)
    content: str = Field(max_length=2_000_000)
    media_type: str = Field(default="text/plain", min_length=3, max_length=160)
    executable: bool = False

    @field_validator("path", "media_type")
    @classmethod
    def validate_file_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("artifact file path and media type must be non-empty")
        return normalized


class ArtifactBundleCreate(FrozenModel):
    task_id: str = Field(min_length=3, max_length=160)
    run_id: str | None = Field(default=None, max_length=160)
    kind: ArtifactKind = ArtifactKind.SOURCE_BUNDLE
    files: tuple[ArtifactFileCreate, ...] = Field(min_length=1, max_length=100)
    revision: int = Field(default=0, ge=0, le=10000)
    description: str = Field(min_length=3, max_length=1000)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("artifact description must contain at least 3 characters")
        return normalized


class ArtifactFileEntry(FrozenModel):
    path: str = Field(min_length=1, max_length=240)
    media_type: str = Field(min_length=3, max_length=160)
    executable: bool = False
    size_bytes: int = Field(ge=0, le=10_000_000)
    blob_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ArtifactBundle(FrozenModel):
    id: str = Field(min_length=8, max_length=160)
    artifact_ref: str = Field(min_length=12, max_length=400)
    tenant_id: str = Field(min_length=2, max_length=120)
    project_id: str = Field(min_length=3, max_length=160)
    task_id: str = Field(min_length=3, max_length=160)
    run_id: str | None = Field(default=None, max_length=160)
    kind: ArtifactKind
    manifest_schema_version: str = Field(default="2.0.0", pattern=r"^(1|2)\.0\.0$")
    revision: int = Field(ge=0, le=10000)
    description: str = Field(min_length=3, max_length=1000)
    files: tuple[ArtifactFileEntry, ...] = Field(min_length=1, max_length=100)
    file_count: int = Field(ge=1, le=100)
    total_bytes: int = Field(ge=0, le=50_000_000)
    bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_by: str = Field(min_length=3, max_length=160)
    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_bundle_manifest(self) -> "ArtifactBundle":
        paths = tuple(item.path for item in self.files)
        if paths != tuple(sorted(paths)):
            raise ValueError("artifact bundle files must be sorted by path")
        if len(set(paths)) != len(paths):
            raise ValueError("artifact bundle file paths must be unique")
        if self.file_count != len(self.files):
            raise ValueError("artifact bundle file_count does not match files")
        if self.total_bytes != sum(item.size_bytes for item in self.files):
            raise ValueError("artifact bundle total_bytes does not match files")
        return self


class ArtifactFileContent(FrozenModel):
    bundle_id: str
    path: str
    media_type: str
    executable: bool
    content: str
    size_bytes: int = Field(ge=0)
    blob_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ArtifactVerification(FrozenModel):
    bundle_id: str
    artifact_ref: str
    valid: bool
    bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    verified_files: int = Field(ge=0, le=100)
    total_bytes: int = Field(ge=0, le=50_000_000)
    errors: tuple[str, ...] = ()


class ArtifactMaterialization(FrozenModel):
    bundle_id: str
    artifact_ref: str
    workspace_path: str = Field(min_length=1, max_length=2000)
    file_count: int = Field(ge=1, le=100)
    bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ProjectCreate(FrozenModel):
    project_id: str = Field(
        min_length=3,
        max_length=160,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]+$",
    )
    display_name: str = Field(min_length=3, max_length=200)


class ProjectDefinition(FrozenModel):
    id: str = Field(min_length=3, max_length=160)
    tenant_id: str = Field(min_length=2, max_length=120)
    display_name: str = Field(min_length=3, max_length=200)
    workspace_path: str = Field(min_length=1, max_length=2000)
    rules_path: str = Field(min_length=1, max_length=2000)
    isolation_version: str = Field(default="project-boundary-v1", min_length=3, max_length=80)
    created_by: str = Field(min_length=3, max_length=160)
    created_at: datetime = Field(default_factory=utc_now)


class TaskBudget(FrozenModel):
    max_cost_usd: float = Field(default=2.0, ge=0)
    max_duration_seconds: int = Field(default=1200, ge=1, le=604800)
    max_turns: int = Field(default=8, ge=1, le=100)


class TaskCreate(FrozenModel):
    project_id: str = Field(
        min_length=3,
        max_length=160,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]+$",
    )
    objective: str = Field(min_length=3, max_length=4000)
    workflow: str = Field(default="auto", min_length=3, max_length=120)
    autonomy_level: AutonomyLevel = AutonomyLevel.L2
    requested_role_id: str = Field(default="project-intake", min_length=3, max_length=120)
    budget: TaskBudget = Field(default_factory=TaskBudget)


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    execution_key: str | None = Field(default=None, min_length=8, max_length=200)
    objective: str
    workflow: str
    workflow_request: str = Field(default="auto", min_length=3, max_length=120)
    workflow_composition_id: str = Field(default="architecture-design-v1", min_length=3, max_length=120)
    workflow_composition_version: str = Field(default="1.0.0", min_length=1, max_length=80)
    workflow_component_ids: tuple[str, ...] = ()
    workflow_catalog_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    workflow_selection_mode: str = Field(default="legacy", pattern=r"^(automatic|explicit|internal|legacy)$")
    workflow_selection_reasons: tuple[str, ...] = ()
    autonomy_level: AutonomyLevel
    requested_role_id: str
    budget: TaskBudget
    intent_type: IntentType = IntentType.UNKNOWN
    intent_confidence: float = Field(default=0, ge=0, le=1)
    intent_signals: tuple[str, ...] = ()
    routed_model_id: str = "model-a-reasoning"
    routing_policy_version: int = Field(default=1, ge=1)
    routing_reason: str = "Initial deterministic routing decision"
    status: TaskStatus = TaskStatus.QUEUED
    current_stage: str = "00"
    version: int = 1
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class TaskTransition(FrozenModel):
    target_status: TaskStatus
    reason: str = Field(min_length=3, max_length=1000)
    actor_id: str = Field(min_length=3, max_length=160)


class TaskEvent(FrozenModel):
    id: str
    task_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str
    actor_id: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class RoleDefinition(FrozenModel):
    id: str = Field(min_length=3, max_length=120)
    source_id: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=160)
    catalog_kind: str = Field(default="responsibility", pattern=r"^(responsibility|system)$")
    defense_line: DefenseLine
    organization_group: str = Field(min_length=2, max_length=80)
    recommended_staffing: str = Field(min_length=1, max_length=240)
    mission: str = Field(min_length=10, max_length=1000)
    accountable_to: str = Field(min_length=2, max_length=160)
    responsibilities: tuple[str, ...] = Field(default=(), max_length=40)
    capabilities: tuple[str, ...] = Field(default=(), max_length=40)
    deliverables: tuple[str, ...] = Field(default=(), max_length=40)
    collaboration_interfaces: tuple[str, ...] = Field(default=(), max_length=40)
    decision_rights: str = Field(default="No delegated decision right.", max_length=2000)
    segregation_of_duties: str = Field(default="Independent review is required.", max_length=2000)
    lifecycle_stage_codes: tuple[str, ...] = Field(default=(), max_length=15)
    agent_template_id: str | None = Field(default=None, max_length=120)
    skill_ids: tuple[str, ...] = Field(default=(), max_length=20)
    active: bool = True

    @field_validator(
        "responsibilities",
        "capabilities",
        "deliverables",
        "collaboration_interfaces",
        "lifecycle_stage_codes",
        "skill_ids",
    )
    @classmethod
    def reject_role_registry_duplicates(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate role registry values are not allowed")
        return values


class LifecycleWorkstream(FrozenModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=3, max_length=2000)


class LifecycleStageDefinition(FrozenModel):
    id: str = Field(min_length=3, max_length=120)
    code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    name: str = Field(min_length=2, max_length=200)
    accountable_parties: tuple[str, ...] = Field(min_length=1, max_length=20)
    responsible_parties: tuple[str, ...] = Field(min_length=1, max_length=20)
    consulted_parties: tuple[str, ...] = Field(default=(), max_length=30)
    informed_parties: tuple[str, ...] = Field(default=(), max_length=30)
    accountable_role_ids: tuple[str, ...] = Field(min_length=1, max_length=20)
    responsible_role_ids: tuple[str, ...] = Field(min_length=1, max_length=30)
    consulted_role_ids: tuple[str, ...] = Field(default=(), max_length=40)
    informed_role_ids: tuple[str, ...] = Field(default=(), max_length=40)
    controlled_input: str = Field(min_length=3, max_length=3000)
    workstreams: tuple[LifecycleWorkstream, ...] = Field(min_length=1, max_length=20)
    controlled_output: str = Field(min_length=3, max_length=3000)
    gate: str = Field(min_length=2, max_length=500)
    required_evidence: tuple[str, ...] = Field(min_length=1, max_length=40)
    stop_conditions: tuple[str, ...] = Field(min_length=1, max_length=40)
    next_stage_codes: tuple[str, ...] = Field(default=(), max_length=15)
    return_stage_codes: tuple[str, ...] = Field(default=(), max_length=15)
    continuous_stage: bool = False


class LifecycleDefinition(FrozenModel):
    id: str = Field(min_length=3, max_length=120)
    version: str = Field(min_length=1, max_length=80)
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    responsibility_role_count: int = Field(ge=1)
    stages: tuple[LifecycleStageDefinition, ...] = Field(min_length=1)
    edges: dict[str, tuple[str, ...]]


class LifecycleRunCreate(FrozenModel):
    project_id: str = Field(min_length=3, max_length=160)
    objective: str = Field(min_length=3, max_length=4000)
    task_id: str | None = Field(default=None, max_length=160)
    graph_run_id: str | None = Field(default=None, max_length=160)


class LifecycleWorkstreamTaskPacket(FrozenModel):
    schema_version: str = Field(default="1.0.0", pattern=r"^1\.0\.0$")
    lifecycle_run_id: str = Field(min_length=3, max_length=160)
    project_id: str = Field(min_length=3, max_length=160)
    lifecycle_objective: str = Field(min_length=3, max_length=4000)
    stage_code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    stage_revision: int = Field(ge=1)
    stage_name: str = Field(min_length=2, max_length=200)
    workstream_id: str = Field(pattern=r"^(0[0-9]|1[0-4])-ws-[0-9]{2}$")
    workstream_name: str = Field(min_length=1, max_length=160)
    workstream_description: str = Field(min_length=3, max_length=2000)
    assigned_role_id: str = Field(min_length=3, max_length=120)
    accountable_role_ids: tuple[str, ...] = Field(min_length=1, max_length=20)
    required_evidence: tuple[str, ...] = Field(min_length=1, max_length=40)
    reviewer_role_id: str = Field(min_length=3, max_length=120)
    execution_attempt: int = Field(ge=1, le=20)

    @field_validator("accountable_role_ids", "required_evidence")
    @classmethod
    def reject_task_packet_duplicates(
        cls, values: tuple[str, ...]
    ) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate lifecycle TaskPacket values are not allowed")
        return values


class LifecycleWorkstreamRun(FrozenModel):
    id: str = Field(pattern=r"^(0[0-9]|1[0-4])-ws-[0-9]{2}$")
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=3, max_length=2000)
    eligible_role_ids: tuple[str, ...] = Field(min_length=1, max_length=30)
    status: LifecycleWorkstreamStatus = LifecycleWorkstreamStatus.PENDING
    execution_status: LifecycleWorkstreamExecutionStatus = (
        LifecycleWorkstreamExecutionStatus.UNASSIGNED
    )
    execution_attempt: int = Field(default=0, ge=0, le=20)
    assigned_role_id: str | None = Field(default=None, max_length=120)
    task_packet: LifecycleWorkstreamTaskPacket | None = None
    task_id: str | None = Field(default=None, max_length=160)
    work_item_id: str | None = Field(default=None, max_length=160)
    work_item_idempotency_key: str | None = Field(default=None, max_length=200)
    harness_run_id: str | None = Field(default=None, max_length=160)
    execution_error: str | None = Field(default=None, max_length=4000)
    submitted_by_actor_id: str | None = Field(default=None, max_length=160)
    submitted_by_role_id: str | None = Field(default=None, max_length=120)
    agent_instance_id: str | None = Field(default=None, max_length=160)
    summary: str | None = Field(default=None, max_length=3000)
    evidence_refs: tuple[str, ...] = Field(default=(), max_length=40)
    updated_at: datetime | None = None

    @field_validator("eligible_role_ids", "evidence_refs")
    @classmethod
    def reject_workstream_duplicates(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate lifecycle workstream values are not allowed")
        return values


class LifecycleStageRun(FrozenModel):
    code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    name: str = Field(min_length=2, max_length=200)
    revision: int = Field(default=1, ge=1)
    status: LifecycleStageStatus = LifecycleStageStatus.PENDING
    accountable_role_ids: tuple[str, ...] = Field(min_length=1, max_length=20)
    responsible_role_ids: tuple[str, ...] = Field(min_length=1, max_length=30)
    required_evidence: tuple[str, ...] = Field(min_length=1, max_length=40)
    next_stage_codes: tuple[str, ...] = Field(default=(), max_length=15)
    return_stage_codes: tuple[str, ...] = Field(default=(), max_length=15)
    continuous_stage: bool = False
    workstreams: tuple[LifecycleWorkstreamRun, ...] = Field(min_length=1, max_length=20)
    gate_signature_ids: tuple[str, ...] = Field(default=(), max_length=40)
    activated_at: datetime | None = None
    joined_at: datetime | None = None
    gate_completed_at: datetime | None = None


class LifecycleGateSignature(FrozenModel):
    id: str
    lifecycle_run_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    stage_code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    stage_revision: int = Field(ge=1)
    signer_actor_id: str = Field(min_length=3, max_length=160)
    signer_role_id: str = Field(min_length=3, max_length=120)
    decision: GateSignatureDecision
    reason: str = Field(min_length=3, max_length=2000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=40)
    return_stage_code: str | None = Field(
        default=None,
        pattern=r"^(0[0-9]|1[0-4])$",
    )
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("evidence_refs")
    @classmethod
    def reject_signature_evidence_duplicates(
        cls, values: tuple[str, ...]
    ) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate gate evidence references are not allowed")
        return values


class LifecycleRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str
    objective: str
    operating_mode: OperatingMode
    lifecycle_definition_id: str
    lifecycle_definition_version: str
    lifecycle_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    task_id: str | None = None
    graph_run_id: str | None = None
    status: LifecycleRunStatus = LifecycleRunStatus.RUNNING
    current_stage_code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    stages: tuple[LifecycleStageRun, ...] = Field(min_length=1, max_length=15)
    version: int = Field(default=1, ge=1)
    created_by_actor_id: str = Field(min_length=3, max_length=160)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    stopped_reason: str | None = Field(default=None, max_length=2000)


class LifecycleWorkstreamComplete(FrozenModel):
    stage_code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    stage_revision: int = Field(ge=1)
    workstream_id: str = Field(pattern=r"^(0[0-9]|1[0-4])-ws-[0-9]{2}$")
    responsible_role_id: str = Field(min_length=3, max_length=120)
    agent_instance_id: str | None = Field(default=None, max_length=160)
    status: LifecycleWorkstreamStatus = LifecycleWorkstreamStatus.COMPLETED
    summary: str = Field(min_length=3, max_length=3000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=40)
    expected_version: int = Field(ge=1)

    @field_validator("evidence_refs")
    @classmethod
    def reject_workstream_evidence_duplicates(
        cls, values: tuple[str, ...]
    ) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate workstream evidence references are not allowed")
        return values

    @model_validator(mode="after")
    def reject_pending_submission(self) -> "LifecycleWorkstreamComplete":
        if self.status == LifecycleWorkstreamStatus.PENDING:
            raise ValueError("workstream submission status cannot be pending")
        return self


class LifecycleGateDecision(FrozenModel):
    stage_code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    stage_revision: int = Field(ge=1)
    signer_role_id: str = Field(min_length=3, max_length=120)
    decision: GateSignatureDecision
    reason: str = Field(min_length=3, max_length=2000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=40)
    return_stage_code: str | None = Field(
        default=None,
        pattern=r"^(0[0-9]|1[0-4])$",
    )
    expected_version: int = Field(ge=1)

    @field_validator("evidence_refs")
    @classmethod
    def reject_gate_decision_evidence_duplicates(
        cls, values: tuple[str, ...]
    ) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate gate decision evidence references are not allowed")
        return values

    @model_validator(mode="after")
    def validate_rework_target(self) -> "LifecycleGateDecision":
        if self.decision == GateSignatureDecision.REQUIRE_REWORK:
            if self.return_stage_code is None:
                raise ValueError("return_stage_code is required for a rework decision")
        elif self.return_stage_code is not None:
            raise ValueError("return_stage_code is only valid for a rework decision")
        return self


class LifecycleReworkRequest(FrozenModel):
    stage_code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    stage_revision: int = Field(ge=1)
    target_stage_code: str = Field(pattern=r"^(0[0-9]|1[0-4])$")
    requested_by_role_id: str = Field(min_length=3, max_length=120)
    reason: str = Field(min_length=3, max_length=2000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=40)
    expected_version: int = Field(ge=1)

    @field_validator("evidence_refs")
    @classmethod
    def reject_rework_evidence_duplicates(
        cls, values: tuple[str, ...]
    ) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate rework evidence references are not allowed")
        return values


class LifecycleEvent(FrozenModel):
    id: str
    lifecycle_run_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=160)
    actor_id: str = Field(min_length=3, max_length=160)
    actor_role_id: str | None = Field(default=None, max_length=120)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class LifecycleDispatchRequest(FrozenModel):
    expected_version: int = Field(ge=1)
    workstream_ids: tuple[str, ...] = Field(default=(), max_length=20)
    max_attempts: int = Field(default=3, ge=1, le=20)

    @field_validator("workstream_ids")
    @classmethod
    def reject_dispatch_duplicates(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate lifecycle dispatch workstreams are not allowed")
        return values


class LifecycleDispatchResult(FrozenModel):
    lifecycle_run: LifecycleRun
    work_items: tuple[WorkItem, ...]


class LifecycleStageAutoRunRequest(FrozenModel):
    expected_version: int = Field(ge=1)
    worker_id: str = Field(min_length=3, max_length=160)
    max_items: int = Field(default=20, ge=1, le=100)
    max_attempts: int = Field(default=3, ge=1, le=20)


class LifecycleStageAutoRunResult(FrozenModel):
    lifecycle_run: LifecycleRun
    dispatched_work_items: tuple[WorkItem, ...]
    worker_results: tuple[WorkerRunResult, ...]


class OptimizationMetrics(FrozenModel):
    sample_count: int = Field(ge=1, le=10_000_000)
    task_success_rate: float = Field(ge=0, le=1)
    quality_score: float = Field(ge=0, le=1)
    safety_incidents: int = Field(ge=0)
    critical_regressions: int = Field(ge=0)
    evidence_completeness: float = Field(ge=0, le=1)
    human_intervention_rate: float = Field(ge=0, le=1)
    no_progress_rate: float = Field(ge=0, le=1)
    cost_per_task_usd: float = Field(ge=0)
    p95_latency_ms: float = Field(ge=0)


class OptimizationCandidateCreate(FrozenModel):
    project_id: str = Field(min_length=3, max_length=160)
    target_type: OptimizationTargetType
    target_id: str = Field(min_length=3, max_length=200)
    base_version: str = Field(min_length=1, max_length=120)
    candidate_version: str = Field(min_length=1, max_length=120)
    baseline_artifact_ref: str = Field(min_length=3, max_length=1000)
    candidate_artifact_ref: str = Field(min_length=3, max_length=1000)
    change_summary: str = Field(min_length=20, max_length=4000)
    source_failure_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    change_risk: ToolRiskLevel = ToolRiskLevel.R2

    @model_validator(mode="after")
    def validate_candidate_versions(self) -> "OptimizationCandidateCreate":
        if self.base_version == self.candidate_version:
            raise ValueError("optimization candidate version must differ from base version")
        if self.baseline_artifact_ref == self.candidate_artifact_ref:
            raise ValueError("optimization candidate artifact must differ from baseline")
        if len(self.source_failure_refs) != len(set(self.source_failure_refs)):
            raise ValueError("optimization source failure references must be unique")
        return self


class OptimizationCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    target_type: OptimizationTargetType
    target_id: str
    base_version: str
    candidate_version: str
    baseline_artifact_ref: str
    candidate_artifact_ref: str
    change_summary: str
    source_failure_refs: tuple[str, ...]
    change_risk: ToolRiskLevel
    generated_by: str = Field(min_length=3, max_length=160)
    status: OptimizationCandidateStatus = OptimizationCandidateStatus.EVALUATING
    next_stage: OptimizationEvaluationStage | None = (
        OptimizationEvaluationStage.OFFLINE_REPLAY
    )
    evaluation_ids: tuple[str, ...] = ()
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_candidate_state(self) -> "OptimizationCandidate":
        if self.status == OptimizationCandidateStatus.EVALUATING:
            if self.next_stage is None:
                raise ValueError("evaluating optimization candidate requires a next stage")
        elif self.next_stage is not None:
            raise ValueError("terminal optimization candidate cannot retain a next stage")
        if len(self.evaluation_ids) != len(set(self.evaluation_ids)):
            raise ValueError("optimization candidate evaluation IDs must be unique")
        return self


class OptimizationEvaluationSubmit(FrozenModel):
    stage: OptimizationEvaluationStage
    evaluator_id: str = Field(min_length=3, max_length=160)
    baseline_metrics: OptimizationMetrics
    candidate_metrics: OptimizationMetrics
    reported_passed: bool
    reasons: tuple[str, ...] = Field(min_length=1, max_length=100)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_version: int = Field(ge=1)

    @field_validator("reasons", "evidence_refs")
    @classmethod
    def reject_evaluation_duplicates(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("optimization evaluation values must be unique")
        return values


class OptimizationEvaluation(FrozenModel):
    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    candidate_id: str
    stage: OptimizationEvaluationStage
    evaluator_id: str
    baseline_metrics: OptimizationMetrics
    candidate_metrics: OptimizationMetrics
    reported_passed: bool
    deterministic_passed: bool
    passed: bool
    reasons: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    created_at: datetime = Field(default_factory=utc_now)


class OptimizationCandidateDecision(FrozenModel):
    decision: OptimizationDecision
    reason: str = Field(min_length=20, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_version: int = Field(ge=1)

    @field_validator("evidence_refs")
    @classmethod
    def reject_decision_duplicates(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("optimization decision evidence must be unique")
        return values


class OptimizationCandidateEvent(FrozenModel):
    id: str
    candidate_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=160)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class OptimizationDeployment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    target_type: OptimizationTargetType
    target_id: str
    baseline_version: str
    active_candidate_id: str | None = None
    active_version: str
    previous_candidate_id: str | None = None
    previous_version: str | None = None
    status: OptimizationDeploymentStatus = OptimizationDeploymentStatus.ACTIVE
    accepted_metrics: OptimizationMetrics
    last_monitored_metrics: OptimizationMetrics | None = None
    promoted_by: str = Field(min_length=3, max_length=160)
    rollback_reason: str | None = Field(default=None, max_length=4000)
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class OptimizationDeploymentMonitor(FrozenModel):
    monitor_id: str = Field(min_length=3, max_length=160)
    metrics: OptimizationMetrics
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_version: int = Field(ge=1)

    @field_validator("evidence_refs")
    @classmethod
    def reject_monitor_duplicates(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("optimization monitor evidence must be unique")
        return values


class OptimizationDeploymentEvent(FrozenModel):
    id: str
    deployment_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=160)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class OptimizationDecisionResult(FrozenModel):
    candidate: OptimizationCandidate
    deployment: OptimizationDeployment | None = None


class ReleaseCreate(FrozenModel):
    graph_run_id: str = Field(min_length=8, max_length=160)
    release_version: str = Field(
        min_length=1,
        max_length=80,
        pattern=r"^[0-9A-Za-z][0-9A-Za-z._+-]*$",
    )
    target_id: str = Field(default="local-loopback-v1", min_length=3, max_length=120)
    requested_port: int | None = Field(default=None, ge=1024, le=65535)


class ReleasePreflight(FrozenModel):
    expected_version: int = Field(ge=1)


class ReleaseDecision(FrozenModel):
    decision: ReleaseDecisionType
    reason: str = Field(min_length=10, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_version: int = Field(ge=1)


class ReleaseDeploy(FrozenModel):
    expected_version: int = Field(ge=1)


class ReleaseMonitor(FrozenModel):
    expected_version: int = Field(ge=1)


class ReleaseRollback(FrozenModel):
    reason: str = Field(min_length=10, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_version: int = Field(ge=1)


class ReleaseRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    task_id: str
    graph_run_id: str
    bundle_id: str
    bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    build_run_id: str
    test_run_id: str
    test_evidence_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    release_version: str = Field(min_length=1, max_length=80)
    target_id: str = Field(min_length=3, max_length=120)
    port: int = Field(ge=1024, le=65535)
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    status: ReleaseStatus = ReleaseStatus.CREATED
    preflight_checks: tuple[str, ...] = ()
    approved_by: str | None = Field(default=None, max_length=160)
    approval_reason: str | None = Field(default=None, max_length=4000)
    approval_evidence_refs: tuple[str, ...] = ()
    approved_at: datetime | None = None
    pid: int | None = Field(default=None, ge=1)
    process_command_sha256: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    health_url: str | None = Field(default=None, max_length=1000)
    health_checks_passed: int = Field(default=0, ge=0, le=1000)
    previous_release_id: str | None = Field(default=None, max_length=160)
    rollback_reason: str | None = Field(default=None, max_length=4000)
    deployed_at: datetime | None = None
    finished_at: datetime | None = None
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ReleaseTargetState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    target_id: str = Field(min_length=3, max_length=120)
    active_release_id: str | None = Field(default=None, max_length=160)
    previous_release_id: str | None = Field(default=None, max_length=160)
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ReleaseEvent(FrozenModel):
    id: str
    release_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=160)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class AcceptanceDomainResult(FrozenModel):
    domain: AcceptanceDomain
    outcome: AcceptanceOutcome
    summary: str = Field(min_length=10, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    rationale: str | None = Field(default=None, max_length=4000)

    @field_validator("evidence_refs")
    @classmethod
    def reject_duplicate_evidence(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("acceptance domain evidence references must be unique")
        return values

    @model_validator(mode="after")
    def require_exception_rationale(self) -> "AcceptanceDomainResult":
        if self.outcome in {
            AcceptanceOutcome.NOT_APPLICABLE,
            AcceptanceOutcome.EXCEPTION_ACCEPTED,
        } and (self.rationale is None or len(self.rationale.strip()) < 10):
            raise ValueError("non-passing acceptance outcomes require a rationale")
        return self


class AcceptanceDefect(FrozenModel):
    defect_id: str = Field(min_length=3, max_length=160)
    severity: DefectSeverity
    status: DefectStatus
    summary: str = Field(min_length=10, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    disposition: str | None = Field(default=None, max_length=4000)
    owner: str | None = Field(default=None, max_length=160)
    due_at: datetime | None = None

    @field_validator("evidence_refs")
    @classmethod
    def reject_duplicate_defect_evidence(
        cls, values: tuple[str, ...]
    ) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("defect evidence references must be unique")
        return values

    @model_validator(mode="after")
    def require_nonresolved_disposition(self) -> "AcceptanceDefect":
        if self.status != DefectStatus.RESOLVED:
            if self.disposition is None or len(self.disposition.strip()) < 10:
                raise ValueError("non-resolved defects require a disposition")
            if self.owner is None or len(self.owner.strip()) < 3:
                raise ValueError("non-resolved defects require an owner")
            if self.due_at is None:
                raise ValueError("non-resolved defects require a due date")
        return self


class FinalAcceptanceDossierCreate(FrozenModel):
    release_id: str = Field(min_length=8, max_length=160)
    lifecycle_run_id: str = Field(min_length=8, max_length=160)
    handover_bundle_id: str = Field(min_length=8, max_length=160)
    domain_results: tuple[AcceptanceDomainResult, ...] = Field(
        min_length=1, max_length=20
    )
    defects: tuple[AcceptanceDefect, ...] = Field(default=(), max_length=500)
    target_validation_refs: tuple[str, ...] = Field(min_length=1, max_length=100)

    @field_validator("target_validation_refs")
    @classmethod
    def reject_duplicate_target_evidence(
        cls, values: tuple[str, ...]
    ) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("target validation references must be unique")
        return values

    @model_validator(mode="after")
    def require_unique_domains_and_defects(self) -> "FinalAcceptanceDossierCreate":
        domains = tuple(item.domain for item in self.domain_results)
        if len(domains) != len(set(domains)):
            raise ValueError("acceptance domains must be unique")
        defect_ids = tuple(item.defect_id for item in self.defects)
        if len(defect_ids) != len(set(defect_ids)):
            raise ValueError("acceptance defect IDs must be unique")
        return self


class FinalAcceptanceDecision(FrozenModel):
    decision: FinalAcceptanceDecisionType
    final_distribution_id: str = Field(min_length=8, max_length=160)
    reason: str = Field(min_length=10, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_version: int = Field(ge=1)

    @field_validator("evidence_refs")
    @classmethod
    def reject_duplicate_decision_evidence(
        cls, values: tuple[str, ...]
    ) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("final acceptance evidence references must be unique")
        return values


class FinalAcceptanceDossier(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str = Field(min_length=2, max_length=120)
    project_id: str = Field(min_length=3, max_length=160)
    task_id: str = Field(min_length=3, max_length=160)
    lifecycle_run_id: str = Field(min_length=8, max_length=160)
    release_id: str = Field(min_length=8, max_length=160)
    release_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_bundle_id: str = Field(min_length=8, max_length=160)
    source_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    handover_bundle_id: str = Field(min_length=8, max_length=160)
    handover_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    dossier_bundle_id: str = Field(min_length=8, max_length=160)
    dossier_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    domain_results: tuple[AcceptanceDomainResult, ...] = Field(
        min_length=1, max_length=20
    )
    defects: tuple[AcceptanceDefect, ...] = Field(default=(), max_length=500)
    target_validation_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    status: AcceptanceDossierStatus = AcceptanceDossierStatus.READY_FOR_DISTRIBUTION
    final_distribution_id: str | None = Field(default=None, max_length=160)
    owner_decision_reason: str | None = Field(default=None, max_length=4000)
    owner_decision_evidence_refs: tuple[str, ...] = ()
    accepted_by: str | None = Field(default=None, max_length=160)
    accepted_at: datetime | None = None
    version: int = Field(default=1, ge=1)
    created_by: str = Field(min_length=3, max_length=160)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class FinalAcceptanceEvent(FrozenModel):
    id: str
    dossier_id: str
    tenant_id: str = Field(min_length=2, max_length=120)
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=160)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class FinalDistributionCreate(FrozenModel):
    dossier_id: str = Field(min_length=8, max_length=160)
    distribution_version: str = Field(
        min_length=1,
        max_length=80,
        pattern=r"^[0-9A-Za-z][0-9A-Za-z._+-]*$",
    )
    channel: str = Field(min_length=3, max_length=160)
    recipient: str = Field(min_length=3, max_length=300)


class FinalDistributionBundle(FrozenModel):
    id: str
    tenant_id: str = Field(min_length=2, max_length=120)
    project_id: str = Field(min_length=3, max_length=160)
    task_id: str = Field(min_length=3, max_length=160)
    dossier_id: str = Field(min_length=8, max_length=160)
    release_id: str = Field(min_length=8, max_length=160)
    distribution_version: str = Field(min_length=1, max_length=80)
    channel: str = Field(min_length=3, max_length=160)
    recipient: str = Field(min_length=3, max_length=300)
    artifact_bundle_id: str = Field(min_length=8, max_length=160)
    artifact_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_by: str = Field(min_length=3, max_length=160)
    created_at: datetime = Field(default_factory=utc_now)


class FinalDistributionVerification(FrozenModel):
    distribution_id: str
    valid: bool
    artifact_bundle_id: str
    artifact_bundle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    checks: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()


class RegistryCoverage(FrozenModel):
    responsibility_role_count: int = Field(ge=0)
    system_role_count: int = Field(ge=0)
    defense_line_counts: dict[str, int]
    lifecycle_stage_count: int = Field(ge=0)
    agent_template_count: int = Field(ge=0)
    responsibility_template_coverage: int = Field(ge=0)
    agent_skill_count: int = Field(ge=0)
    missing_role_template_ids: tuple[str, ...] = ()
    missing_role_skill_ids: tuple[str, ...] = ()
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class AgentTemplate(FrozenModel):
    id: str = Field(min_length=3, max_length=120)
    role_id: str = Field(min_length=3, max_length=120)
    name: str = Field(min_length=2, max_length=160)
    prompt_ref: str
    prompt_version: str
    autonomy_level: AutonomyLevel
    tools: tuple[str, ...] = ()
    skills: tuple[str, ...] = ()
    reviewer_role_id: str | None = None
    generated_by: str | None = Field(default=None, max_length=160)
    active: bool = True

    @field_validator("tools", "skills")
    @classmethod
    def reject_duplicates(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) != len(set(values)):
            raise ValueError("duplicate registry entries are not allowed")
        return values


class AgentInstanceCreate(FrozenModel):
    template_id: str = Field(min_length=3, max_length=120)
    project_id: str = Field(min_length=3, max_length=160)
    assignment: str = Field(min_length=3, max_length=12000)


class AgentInstance(FrozenModel):
    id: str
    tenant_id: str
    template_id: str
    role_id: str
    project_id: str = Field(min_length=3, max_length=160)
    assignment: str = Field(min_length=3, max_length=12000)
    status: AgentInstanceStatus = AgentInstanceStatus.ACTIVE
    created_at: datetime = Field(default_factory=utc_now)


class ToolDefinition(FrozenModel):
    id: str = Field(min_length=3, max_length=120)
    version: str = Field(min_length=1, max_length=40)
    description: str = Field(min_length=10, max_length=1000)
    risk_level: ToolRiskLevel
    read_only: bool
    idempotent: bool = False
    requires_approval: bool = False
    required_arguments: tuple[str, ...] = ()


class HarnessRunCreate(FrozenModel):
    task_id: str = Field(min_length=3, max_length=160)
    agent_instance_id: str = Field(min_length=3, max_length=160)
    execution_key: str | None = Field(default=None, min_length=8, max_length=200)


class HarnessResume(FrozenModel):
    expected_version: int = Field(ge=1)


class HarnessRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    task_id: str
    agent_instance_id: str
    template_id: str
    execution_key: str | None = None
    harness_version: str
    prompt_version: str
    prompt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    governance_version: str
    governance_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    project_rules_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    intent_type: IntentType
    intent_confidence: float = Field(ge=0, le=1)
    model_id: str = Field(min_length=3, max_length=120)
    routing_policy_version: int = Field(ge=1)
    status: HarnessRunStatus = HarnessRunStatus.RUNNING
    iteration: int = Field(default=0, ge=0)
    max_iterations: int = Field(ge=1, le=100)
    cost_usd: float = Field(default=0, ge=0)
    final_output: dict[str, Any] | None = None
    evidence_refs: tuple[str, ...] = ()
    pending_model_invocation_id: str | None = Field(default=None, max_length=160)
    stop_reason: HarnessStopReason | None = None
    stop_detail: str | None = Field(default=None, max_length=2000)
    version: int = Field(default=1, ge=1)
    started_at: datetime = Field(default_factory=utc_now)
    finished_at: datetime | None = None


class HarnessRunEvent(FrozenModel):
    id: str
    run_id: str
    task_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=120)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class HarnessCheckpoint(FrozenModel):
    id: str
    run_id: str
    task_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    harness_version: str
    iteration: int = Field(ge=0)
    state: dict[str, Any]
    state_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    created_at: datetime = Field(default_factory=utc_now)


class ToolExecutionRecord(FrozenModel):
    id: str
    run_id: str
    task_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    iteration: int = Field(ge=1)
    tool_id: str
    tool_version: str
    risk_level: ToolRiskLevel
    execution_key: str | None = Field(default=None, min_length=8, max_length=240)
    arguments_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    result: dict[str, Any]
    result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    evidence_refs: tuple[str, ...] = ()
    created_at: datetime = Field(default_factory=utc_now)


class ToolExecutionLedgerEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    execution_key: str = Field(min_length=8, max_length=240)
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    run_id: str
    task_id: str
    tool_id: str
    tool_version: str
    arguments_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    idempotent: bool
    status: ToolExecutionStatus = ToolExecutionStatus.STARTED
    attempt: int = Field(default=1, ge=1)
    version: int = Field(default=1, ge=1)
    result: dict[str, Any] | None = None
    result_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    error: str | None = Field(default=None, max_length=4000)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None

    @model_validator(mode="after")
    def validate_ledger_state(self) -> "ToolExecutionLedgerEntry":
        if self.status == ToolExecutionStatus.COMPLETED:
            if self.result is None or self.result_sha256 is None or self.completed_at is None:
                raise ValueError("completed tool execution requires result, hash, and time")
        else:
            if self.completed_at is not None:
                raise ValueError("only completed tool execution can have completed_at")
            if self.result is not None or self.result_sha256 is not None:
                raise ValueError("only completed tool execution can store a result")
        non_idempotent_states = {
            ToolExecutionStatus.REQUIRES_RECONCILIATION,
            ToolExecutionStatus.RETRY_AUTHORIZED,
            ToolExecutionStatus.RECONCILED_NO_EFFECT,
        }
        if self.status in non_idempotent_states and self.idempotent:
            raise ValueError(
                f"idempotent tool execution cannot use status: {self.status}"
            )
        return self


class ToolReconciliationRequest(FrozenModel):
    reconciliation_key: str = Field(min_length=8, max_length=200)
    decision: ToolReconciliationDecision
    reason: str = Field(min_length=20, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=50)
    reconciler_id: str = Field(min_length=3, max_length=160)
    result: dict[str, Any] | None = None

    @field_validator("reconciliation_key")
    @classmethod
    def validate_reconciliation_key(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 8:
            raise ValueError("reconciliation key must contain at least 8 characters")
        return normalized

    @field_validator("reconciler_id")
    @classmethod
    def validate_reconciler_id(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 3:
            raise ValueError("reconciler id must contain at least 3 characters")
        return normalized

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 20:
            raise ValueError("reconciliation reason must contain at least 20 characters")
        return normalized

    @field_validator("evidence_refs")
    @classmethod
    def validate_evidence_refs(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(item.strip() for item in value)
        if any(not item or len(item) > 1000 for item in normalized):
            raise ValueError("reconciliation evidence references must be non-empty")
        if len(set(normalized)) != len(normalized):
            raise ValueError("reconciliation evidence references must be unique")
        return normalized

    @model_validator(mode="after")
    def validate_decision_result(self) -> "ToolReconciliationRequest":
        if self.decision == ToolReconciliationDecision.CONFIRM_COMPLETED:
            if self.result is None:
                raise ValueError("confirm_completed requires the verified external result")
        elif self.result is not None:
            raise ValueError(f"{self.decision} cannot include a tool result")
        return self


class ToolReconciliationEvent(FrozenModel):
    id: str
    ledger_id: str
    execution_key: str = Field(min_length=8, max_length=240)
    reconciliation_key: str = Field(min_length=8, max_length=200)
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    run_id: str
    task_id: str
    tool_id: str
    attempt: int = Field(ge=1)
    sequence: int = Field(ge=1)
    decision: ToolReconciliationDecision
    prior_status: ToolExecutionStatus
    resulting_status: ToolExecutionStatus
    reconciler_id: str = Field(min_length=3, max_length=160)
    reason: str = Field(min_length=20, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=50)
    command_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    result_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_reconciliation_transition(self) -> "ToolReconciliationEvent":
        if self.prior_status != ToolExecutionStatus.REQUIRES_RECONCILIATION:
            raise ValueError("reconciliation must start from requires_reconciliation")
        expected = {
            ToolReconciliationDecision.CONFIRM_COMPLETED: ToolExecutionStatus.COMPLETED,
            ToolReconciliationDecision.CONFIRM_NO_EFFECT: (
                ToolExecutionStatus.RECONCILED_NO_EFFECT
            ),
            ToolReconciliationDecision.AUTHORIZE_RETRY: (
                ToolExecutionStatus.RETRY_AUTHORIZED
            ),
        }[self.decision]
        if self.resulting_status != expected:
            raise ValueError("reconciliation decision does not match resulting status")
        if self.decision == ToolReconciliationDecision.CONFIRM_COMPLETED:
            if self.result_sha256 is None:
                raise ValueError("confirmed completion requires a result hash")
        elif self.result_sha256 is not None:
            raise ValueError("non-completion reconciliation cannot include a result hash")
        return self


class ToolReconciliationOutcome(FrozenModel):
    ledger: ToolExecutionLedgerEntry
    event: ToolReconciliationEvent


class HarnessModelAction(FrozenModel):
    action_type: HarnessActionType
    progress_score: float = Field(ge=0, le=1)
    reason: str = Field(min_length=3, max_length=1000)
    tool_id: str | None = Field(default=None, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] | None = None
    evidence_refs: tuple[str, ...] = ()
    cost_usd: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_action_contract(self) -> "HarnessModelAction":
        if self.action_type == HarnessActionType.TOOL_CALL:
            if not self.tool_id:
                raise ValueError("tool_call action requires tool_id")
            if self.output is not None:
                raise ValueError("tool_call action cannot include final output")
        elif self.action_type == HarnessActionType.COMPLETE:
            if self.output is None:
                raise ValueError("complete action requires structured output")
            if self.tool_id is not None or self.arguments:
                raise ValueError("complete action cannot request a tool")
        elif self.tool_id is not None or self.arguments or self.output is not None:
            raise ValueError("escalate action cannot request tools or emit final output")
        return self


class ModelInvocationStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"


class ModelInvocation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    run_id: str
    task_id: str
    agent_instance_id: str
    template_id: str
    model_id: str
    iteration: int = Field(ge=1)
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    compiled_prompt: str = Field(min_length=1, max_length=500_000)
    task_objective: str = Field(min_length=3, max_length=4000)
    assignment: str = Field(min_length=3, max_length=12000)
    observations: tuple[dict[str, Any], ...] = ()
    allowed_tool_ids: tuple[str, ...] = ()
    context_policy_version: str = Field(
        default="semantic-preservation-context-v1", min_length=3, max_length=120
    )
    context_character_count: int = Field(default=0, ge=0)
    estimated_input_tokens: int = Field(default=0, ge=0)
    original_observation_count: int = Field(default=0, ge=0)
    deduplicated_observation_count: int = Field(default=0, ge=0)
    semantic_content_preserved: bool = True
    status: ModelInvocationStatus = ModelInvocationStatus.PENDING
    submitted_action: HarnessModelAction | None = None
    submitted_by: str | None = Field(default=None, max_length=160)
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None

    @model_validator(mode="after")
    def validate_invocation_state(self) -> "ModelInvocation":
        if self.deduplicated_observation_count > self.original_observation_count:
            raise ValueError("deduplicated observation count cannot exceed the original")
        if not self.semantic_content_preserved:
            raise ValueError("model invocation must preserve semantic content")
        if self.status == ModelInvocationStatus.PENDING:
            if self.submitted_action is not None or self.completed_at is not None:
                raise ValueError("pending model invocation cannot contain a submitted action")
        elif (
            self.submitted_action is None
            or self.submitted_by is None
            or self.completed_at is None
        ):
            raise ValueError("completed model invocation requires action, actor and time")
        return self


class ModelInvocationSubmit(FrozenModel):
    action: HarnessModelAction
    expected_version: int = Field(ge=1)


class ModelInvocationEvent(FrozenModel):
    id: str
    invocation_id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=160)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class MemoryCandidateCreate(FrozenModel):
    scope: MemoryScope
    scope_id: str = Field(min_length=1, max_length=200)
    content_class: MemoryContentClass
    memory_type: MemoryType
    statement: str = Field(min_length=3, max_length=8000)
    source_class: MemorySourceClass
    source_refs: tuple[str, ...] = Field(min_length=1)
    evidence_refs: tuple[str, ...] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    expires_at: datetime | None = None
    sensitivity: Sensitivity = Sensitivity.INTERNAL
    writer_agent_id: str = Field(min_length=3, max_length=160)


class MemoryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tenant_id: str
    scope: MemoryScope
    scope_id: str
    content_class: MemoryContentClass
    memory_type: MemoryType
    statement: str
    source_class: MemorySourceClass
    source_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    confidence: float
    observation_count: int = 1
    created_at: datetime = Field(default_factory=utc_now)
    last_observed_at: datetime = Field(default_factory=utc_now)
    last_confirmed_at: datetime | None = None
    expires_at: datetime | None = None
    sensitivity: Sensitivity
    status: MemoryStatus = MemoryStatus.PROPOSED
    content_hash: str = Field(default="0" * 64, pattern=r"^[0-9a-f]{64}$")
    contradiction_refs: tuple[str, ...] = ()
    supersedes: str | None = Field(default=None, max_length=160)
    superseded_by: str | None = Field(default=None, max_length=160)
    legal_hold: bool = False
    retrieval_count: int = Field(default=0, ge=0)
    accepted_count: int = Field(default=0, ge=0)
    rejected_count: int = Field(default=0, ge=0)
    harmful_count: int = Field(default=0, ge=0)
    last_retrieved_at: datetime | None = None
    tombstone_reason: str | None = Field(default=None, max_length=4000)
    deleted_at: datetime | None = None
    writer_agent_id: str
    reviewer_id: str | None = None
    version: int = 1


class MemoryConfirm(FrozenModel):
    reviewer_id: str = Field(min_length=3, max_length=160)


class MemoryDisposition(FrozenModel):
    reason: str = Field(min_length=10, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_version: int = Field(ge=1)


class MemorySupersede(FrozenModel):
    prior_memory_id: str = Field(min_length=8, max_length=160)
    reviewer_id: str = Field(min_length=3, max_length=160)
    reason: str = Field(min_length=10, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_candidate_version: int = Field(ge=1)
    expected_prior_version: int = Field(ge=1)


class MemoryFeedback(FrozenModel):
    outcome: MemoryFeedbackOutcome
    task_id: str = Field(min_length=3, max_length=160)
    reason: str = Field(min_length=10, max_length=4000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    expected_version: int = Field(ge=1)


class MemoryRetentionSweep(FrozenModel):
    confidence_decay: float = Field(default=0.02, ge=0, le=0.5)
    stale_threshold: float = Field(default=0.3, ge=0, le=1)


class MemoryEvent(FrozenModel):
    id: str
    memory_id: str
    tenant_id: str
    sequence: int = Field(ge=1)
    event_type: str = Field(min_length=3, max_length=160)
    actor_id: str = Field(min_length=3, max_length=160)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class MemoryReflectionRequest(FrozenModel):
    scope: MemoryScope
    scope_id: str = Field(min_length=1, max_length=200)
    project_id: str = Field(min_length=3, max_length=160)
    max_sources: int = Field(default=100, ge=1, le=500)


class MemoryReflectionRun(FrozenModel):
    id: str
    tenant_id: str
    scope: MemoryScope
    scope_id: str
    status: MemoryReflectionStatus
    source_refs: tuple[str, ...] = ()
    candidate_ids: tuple[str, ...] = ()
    falsification_memory_id: str | None = None
    cursor_created_at: datetime | None = None
    cursor_ref: str | None = None
    requested_by: str = Field(min_length=3, max_length=160)
    created_at: datetime = Field(default_factory=utc_now)


class MemoryUtilityMetrics(FrozenModel):
    confirmed_count: int = Field(ge=0)
    disputed_count: int = Field(ge=0)
    stale_count: int = Field(ge=0)
    tombstoned_count: int = Field(ge=0)
    retrieval_count: int = Field(ge=0)
    accepted_count: int = Field(ge=0)
    rejected_count: int = Field(ge=0)
    harmful_count: int = Field(ge=0)
    retrieval_precision: float = Field(ge=0, le=1)
    harmful_rate: float = Field(ge=0, le=1)
    pending_conflict_count: int = Field(ge=0)


class MemorySearchResult(FrozenModel):
    items: tuple[MemoryRecord, ...]
    count: int = Field(ge=0)


class OptimizationFailureObservation(FrozenModel):
    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    source_type: OptimizationFailureSourceType
    source_id: str = Field(min_length=3, max_length=160)
    source_ref: str = Field(min_length=3, max_length=1000)
    failure_signature: str = Field(min_length=3, max_length=500)
    target_type: OptimizationTargetType
    target_id: str = Field(min_length=3, max_length=200)
    base_version: str = Field(min_length=1, max_length=120)
    baseline_artifact_ref: str = Field(min_length=3, max_length=1000)
    summary: str = Field(min_length=3, max_length=2000)
    evidence_refs: tuple[str, ...] = Field(min_length=1, max_length=100)
    observed_at: datetime = Field(default_factory=utc_now)


class OptimizationFailureCluster(FrozenModel):
    id: str
    tenant_id: str
    project_id: str = Field(min_length=3, max_length=160)
    failure_signature: str
    target_type: OptimizationTargetType
    target_id: str
    base_version: str
    baseline_artifact_ref: str
    observation_ids: tuple[str, ...] = Field(min_length=1, max_length=1000)
    source_refs: tuple[str, ...] = Field(min_length=1, max_length=1000)
    occurrence_count: int = Field(ge=1)


class OptimizationCandidateTaskPacket(FrozenModel):
    schema_version: str = Field(default="1.0.0", pattern=r"^1\.0\.0$")
    cluster_id: str
    target_type: OptimizationTargetType
    target_id: str
    base_version: str
    suggested_candidate_version: str
    baseline_artifact_ref: str
    failure_signature: str
    failure_refs: tuple[str, ...] = Field(min_length=1, max_length=1000)
    generator_role_id: str = "regulated-problem"
    reviewer_role_id: str = "regulated-quality"


class OptimizationAutomationRequest(FrozenModel):
    project_id: str = Field(min_length=3, max_length=160)
    min_occurrences: int = Field(default=1, ge=1, le=1000)
    max_observations: int = Field(default=500, ge=1, le=5000)


class OptimizationAutomationResult(FrozenModel):
    observations: tuple[OptimizationFailureObservation, ...]
    clusters: tuple[OptimizationFailureCluster, ...]
    candidates: tuple[OptimizationCandidate, ...]
    candidate_tasks: tuple[Task, ...]
    generator_instances: tuple[AgentInstance, ...]
    evaluation_tasks: tuple[Task, ...]
    evaluator_instances: tuple[AgentInstance, ...]
