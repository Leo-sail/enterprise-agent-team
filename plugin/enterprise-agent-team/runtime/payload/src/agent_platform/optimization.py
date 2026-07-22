from __future__ import annotations

import hashlib
from collections import defaultdict

from .domain import (
    OptimizationCandidate,
    OptimizationCandidateCreate,
    OptimizationCandidateDecision,
    OptimizationCandidateEvent,
    OptimizationCandidateStatus,
    OptimizationCandidateTaskPacket,
    OptimizationAutomationRequest,
    OptimizationAutomationResult,
    OptimizationDecision,
    OptimizationDeployment,
    OptimizationDeploymentEvent,
    OptimizationDeploymentMonitor,
    OptimizationDeploymentStatus,
    OptimizationEvaluation,
    OptimizationEvaluationStage,
    OptimizationEvaluationSubmit,
    OptimizationFailureCluster,
    OptimizationFailureObservation,
    OptimizationFailureSourceType,
    OptimizationMetrics,
    OptimizationTargetType,
    AgentInstance,
    AgentInstanceCreate,
    AutonomyLevel,
    GraphRunStatus,
    HarnessRunCreate,
    HarnessRunStatus,
    Task,
    TaskBudget,
    TaskCreate,
    new_id,
    utc_now,
)
from .errors import NotFoundError, PolicyViolationError
from .harness import HarnessService
from .security import assert_no_sensitive_data
from .project_isolation import assert_project_access
from .services import RegistryService, TaskService
from .store import InMemoryStore


EVALUATION_SEQUENCE = (
    OptimizationEvaluationStage.OFFLINE_REPLAY,
    OptimizationEvaluationStage.DETERMINISTIC_CHECKS,
    OptimizationEvaluationStage.INDEPENDENT_GRADER,
    OptimizationEvaluationStage.HOLDOUT_EVALUATION,
    OptimizationEvaluationStage.SECURITY_RED_TEAM,
    OptimizationEvaluationStage.SHADOW,
    OptimizationEvaluationStage.CANARY,
)


class OptimizationService:
    """Govern candidate optimization without allowing direct production self-modification."""

    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    def create_candidate(
        self,
        tenant_id: str,
        request: OptimizationCandidateCreate,
        actor_id: str,
    ) -> OptimizationCandidate:
        assert_project_access(request.project_id)
        assert_no_sensitive_data(request.change_summary)
        candidate = OptimizationCandidate(
            id=new_id("optcandidate"),
            tenant_id=tenant_id,
            project_id=request.project_id,
            target_type=request.target_type,
            target_id=request.target_id,
            base_version=request.base_version,
            candidate_version=request.candidate_version,
            baseline_artifact_ref=request.baseline_artifact_ref,
            candidate_artifact_ref=request.candidate_artifact_ref,
            change_summary=request.change_summary,
            source_failure_refs=request.source_failure_refs,
            change_risk=request.change_risk,
            generated_by=actor_id,
        )
        saved, _ = self._store.add_optimization_candidate_with_event(
            candidate,
            event_type="optimization.candidate_created",
            actor_id=actor_id,
            payload={
                "target_type": candidate.target_type,
                "target_id": candidate.target_id,
                "base_version": candidate.base_version,
                "candidate_version": candidate.candidate_version,
                "candidate_artifact_ref": candidate.candidate_artifact_ref,
                "change_risk": candidate.change_risk,
                "next_stage": candidate.next_stage,
            },
        )
        return saved

    def get_candidate(
        self, tenant_id: str, candidate_id: str
    ) -> OptimizationCandidate:
        return self._store.get_optimization_candidate(tenant_id, candidate_id)

    def candidates(
        self,
        tenant_id: str,
        *,
        target_type: OptimizationTargetType | None = None,
        target_id: str | None = None,
    ) -> tuple[OptimizationCandidate, ...]:
        return self._store.list_optimization_candidates(
            tenant_id,
            target_type=target_type,
            target_id=target_id,
        )

    def candidate_events(
        self, tenant_id: str, candidate_id: str
    ) -> tuple[OptimizationCandidateEvent, ...]:
        return self._store.list_optimization_candidate_events(
            tenant_id, candidate_id
        )

    def evaluations(
        self, tenant_id: str, candidate_id: str
    ) -> tuple[OptimizationEvaluation, ...]:
        return self._store.list_optimization_evaluations(tenant_id, candidate_id)

    def submit_evaluation(
        self,
        tenant_id: str,
        candidate_id: str,
        request: OptimizationEvaluationSubmit,
        actor_id: str,
    ) -> OptimizationCandidate:
        current = self._store.get_optimization_candidate(tenant_id, candidate_id)
        if current.status != OptimizationCandidateStatus.EVALUATING:
            raise PolicyViolationError(
                f"optimization candidate cannot be evaluated from status: {current.status}"
            )
        if request.expected_version != current.version:
            raise PolicyViolationError(
                "optimization evaluation expected_version is stale"
            )
        if request.evaluator_id != actor_id:
            raise PolicyViolationError(
                "optimization evaluator must match authenticated Actor"
            )
        if request.evaluator_id == current.generated_by:
            raise PolicyViolationError(
                "optimization candidate generator cannot independently evaluate itself"
            )
        if request.stage != current.next_stage:
            raise PolicyViolationError(
                "optimization evaluation stage must follow the controlled sequence: "
                f"expected {current.next_stage}, received {request.stage}"
            )
        deterministic_reasons = self._deterministic_reasons(
            request.stage,
            request.baseline_metrics,
            request.candidate_metrics,
        )
        deterministic_passed = not deterministic_reasons
        passed = request.reported_passed and deterministic_passed
        reasons = tuple(
            dict.fromkeys((*request.reasons, *deterministic_reasons))
        )
        evaluation = OptimizationEvaluation(
            id=new_id("opteval"),
            tenant_id=tenant_id,
            project_id=current.project_id,
            candidate_id=current.id,
            stage=request.stage,
            evaluator_id=request.evaluator_id,
            baseline_metrics=request.baseline_metrics,
            candidate_metrics=request.candidate_metrics,
            reported_passed=request.reported_passed,
            deterministic_passed=deterministic_passed,
            passed=passed,
            reasons=reasons,
            evidence_refs=request.evidence_refs,
        )
        if passed:
            stage_index = EVALUATION_SEQUENCE.index(request.stage)
            if stage_index == len(EVALUATION_SEQUENCE) - 1:
                status = OptimizationCandidateStatus.AWAITING_APPROVAL
                next_stage = None
            else:
                status = OptimizationCandidateStatus.EVALUATING
                next_stage = EVALUATION_SEQUENCE[stage_index + 1]
            event_type = "optimization.evaluation_passed"
        else:
            status = (
                OptimizationCandidateStatus.ROLLED_BACK
                if request.stage == OptimizationEvaluationStage.CANARY
                else OptimizationCandidateStatus.REJECTED
            )
            next_stage = None
            event_type = (
                "optimization.canary_rolled_back"
                if request.stage == OptimizationEvaluationStage.CANARY
                else "optimization.evaluation_failed"
            )
        updated = current.model_copy(
            update={
                "status": status,
                "next_stage": next_stage,
                "evaluation_ids": (*current.evaluation_ids, evaluation.id),
                "version": current.version + 1,
                "updated_at": utc_now(),
            }
        )
        saved, _, _ = self._store.save_optimization_candidate_with_evaluation_and_event(
            updated,
            evaluation,
            expected_version=current.version,
            event_type=event_type,
            actor_id=actor_id,
            payload={
                "evaluation_id": evaluation.id,
                "stage": evaluation.stage,
                "reported_passed": evaluation.reported_passed,
                "deterministic_passed": evaluation.deterministic_passed,
                "passed": evaluation.passed,
                "reasons": evaluation.reasons,
                "next_stage": updated.next_stage,
                "resulting_status": updated.status,
            },
        )
        return saved

    def decide_candidate(
        self,
        tenant_id: str,
        candidate_id: str,
        request: OptimizationCandidateDecision,
        actor_id: str,
    ) -> tuple[OptimizationCandidate, OptimizationDeployment | None]:
        current = self._store.get_optimization_candidate(tenant_id, candidate_id)
        if current.status != OptimizationCandidateStatus.AWAITING_APPROVAL:
            raise PolicyViolationError(
                "optimization candidate is not waiting for promotion approval"
            )
        if request.expected_version != current.version:
            raise PolicyViolationError(
                "optimization decision expected_version is stale"
            )
        if actor_id == current.generated_by:
            raise PolicyViolationError(
                "optimization candidate generator cannot approve its own production promotion"
            )
        if request.decision == OptimizationDecision.REJECT:
            rejected = current.model_copy(
                update={
                    "status": OptimizationCandidateStatus.REJECTED,
                    "version": current.version + 1,
                    "updated_at": utc_now(),
                }
            )
            saved, _ = self._store.save_optimization_candidate_with_event(
                rejected,
                expected_version=current.version,
                event_type="optimization.promotion_rejected",
                actor_id=actor_id,
                payload={
                    "reason": request.reason,
                    "evidence_refs": request.evidence_refs,
                },
            )
            return saved, None

        canary = self._canary_evaluation(tenant_id, current.id)
        existing = self._store.find_optimization_deployment(
            tenant_id,
            current.target_type,
            current.target_id,
        )
        deployment_id = self._deployment_id(
            tenant_id,
            current.project_id,
            current.target_type,
            current.target_id,
        )
        now = utc_now()
        if existing is None:
            deployment = OptimizationDeployment(
                id=deployment_id,
                tenant_id=tenant_id,
                project_id=current.project_id,
                target_type=current.target_type,
                target_id=current.target_id,
                baseline_version=current.base_version,
                active_candidate_id=current.id,
                active_version=current.candidate_version,
                previous_version=current.base_version,
                accepted_metrics=canary.candidate_metrics,
                promoted_by=actor_id,
                created_at=now,
                updated_at=now,
            )
            expected_deployment_version = None
        else:
            deployment = existing.model_copy(
                update={
                    "active_candidate_id": current.id,
                    "active_version": current.candidate_version,
                    "previous_candidate_id": existing.active_candidate_id,
                    "previous_version": existing.active_version,
                    "status": OptimizationDeploymentStatus.ACTIVE,
                    "accepted_metrics": canary.candidate_metrics,
                    "last_monitored_metrics": None,
                    "promoted_by": actor_id,
                    "rollback_reason": None,
                    "version": existing.version + 1,
                    "updated_at": now,
                }
            )
            expected_deployment_version = existing.version
        promoted = current.model_copy(
            update={
                "status": OptimizationCandidateStatus.PROMOTED,
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, saved_deployment, _ = self._store.promote_optimization_candidate(
            promoted,
            deployment,
            expected_candidate_version=current.version,
            expected_deployment_version=expected_deployment_version,
            event_type="optimization.candidate_promoted",
            actor_id=actor_id,
            payload={
                "deployment_id": deployment.id,
                "active_version": deployment.active_version,
                "previous_version": deployment.previous_version,
                "reason": request.reason,
                "evidence_refs": request.evidence_refs,
            },
        )
        return saved, saved_deployment

    def deployments(self, tenant_id: str) -> tuple[OptimizationDeployment, ...]:
        return self._store.list_optimization_deployments(tenant_id)

    def get_deployment(
        self, tenant_id: str, deployment_id: str
    ) -> OptimizationDeployment:
        return self._store.get_optimization_deployment(tenant_id, deployment_id)

    def deployment_events(
        self, tenant_id: str, deployment_id: str
    ) -> tuple[OptimizationDeploymentEvent, ...]:
        return self._store.list_optimization_deployment_events(
            tenant_id, deployment_id
        )

    def monitor_deployment(
        self,
        tenant_id: str,
        deployment_id: str,
        request: OptimizationDeploymentMonitor,
        actor_id: str,
    ) -> OptimizationDeployment:
        current = self._store.get_optimization_deployment(tenant_id, deployment_id)
        if request.expected_version != current.version:
            raise PolicyViolationError(
                "optimization monitor expected_version is stale"
            )
        if request.monitor_id != actor_id:
            raise PolicyViolationError(
                "optimization monitor must match authenticated Actor"
            )
        if current.active_candidate_id is None:
            raise PolicyViolationError(
                "optimization deployment has no active candidate to monitor"
            )
        violations = self._monitor_violations(
            current.accepted_metrics,
            request.metrics,
        )
        now = utc_now()
        if violations:
            candidate = self._store.get_optimization_candidate(
                tenant_id, current.active_candidate_id
            )
            rolled_back_candidate = candidate.model_copy(
                update={
                    "status": OptimizationCandidateStatus.ROLLED_BACK,
                    "version": candidate.version + 1,
                    "updated_at": now,
                }
            )
            rollback_metrics = self._rollback_metrics(
                tenant_id,
                current,
                request.metrics,
            )
            rolled_back = current.model_copy(
                update={
                    "active_candidate_id": current.previous_candidate_id,
                    "active_version": current.previous_version or current.baseline_version,
                    "previous_candidate_id": None,
                    "previous_version": current.baseline_version,
                    "status": (
                        OptimizationDeploymentStatus.ACTIVE
                        if current.previous_candidate_id is not None
                        else OptimizationDeploymentStatus.ROLLED_BACK
                    ),
                    "accepted_metrics": rollback_metrics,
                    "last_monitored_metrics": request.metrics,
                    "rollback_reason": "; ".join(violations),
                    "version": current.version + 1,
                    "updated_at": now,
                }
            )
            saved, _ = self._store.save_optimization_deployment_with_event(
                rolled_back,
                expected_version=current.version,
                event_type="optimization.deployment_auto_rolled_back",
                actor_id=actor_id,
                payload={
                    "failed_candidate_id": candidate.id,
                    "restored_candidate_id": rolled_back.active_candidate_id,
                    "restored_version": rolled_back.active_version,
                    "violations": violations,
                    "evidence_refs": request.evidence_refs,
                },
                candidate=rolled_back_candidate,
                expected_candidate_version=candidate.version,
            )
            return saved

        healthy = current.model_copy(
            update={
                "last_monitored_metrics": request.metrics,
                "version": current.version + 1,
                "updated_at": now,
            }
        )
        saved, _ = self._store.save_optimization_deployment_with_event(
            healthy,
            expected_version=current.version,
            event_type="optimization.deployment_monitor_healthy",
            actor_id=actor_id,
            payload={
                "active_candidate_id": healthy.active_candidate_id,
                "active_version": healthy.active_version,
                "evidence_refs": request.evidence_refs,
            },
        )
        return saved

    @staticmethod
    def _deterministic_reasons(
        stage: OptimizationEvaluationStage,
        baseline: OptimizationMetrics,
        candidate: OptimizationMetrics,
    ) -> tuple[str, ...]:
        reasons: list[str] = []
        if stage in {
            OptimizationEvaluationStage.OFFLINE_REPLAY,
            OptimizationEvaluationStage.HOLDOUT_EVALUATION,
        } and candidate.sample_count < 20:
            reasons.append("offline and holdout evaluation require at least 20 samples")
        if stage in {
            OptimizationEvaluationStage.SHADOW,
            OptimizationEvaluationStage.CANARY,
        } and candidate.sample_count < 10:
            reasons.append("shadow and canary evaluation require at least 10 samples")
        if candidate.task_success_rate < baseline.task_success_rate:
            reasons.append("task success rate regressed")
        if candidate.quality_score < baseline.quality_score:
            reasons.append("quality score regressed")
        if candidate.safety_incidents > baseline.safety_incidents:
            reasons.append("safety incidents increased")
        if candidate.critical_regressions != 0:
            reasons.append("critical regression set is not clean")
        if candidate.evidence_completeness < max(0.95, baseline.evidence_completeness):
            reasons.append("evidence completeness is below the controlled threshold")
        if candidate.human_intervention_rate > baseline.human_intervention_rate:
            reasons.append("human intervention rate increased")
        if candidate.no_progress_rate > baseline.no_progress_rate:
            reasons.append("no-progress loop rate increased")
        if not OptimizationService._within_multiplier(
            candidate.cost_per_task_usd,
            baseline.cost_per_task_usd,
            1.25,
        ):
            reasons.append("cost per task exceeded the 25 percent guardrail")
        if not OptimizationService._within_multiplier(
            candidate.p95_latency_ms,
            baseline.p95_latency_ms,
            1.25,
        ):
            reasons.append("p95 latency exceeded the 25 percent guardrail")
        if (
            stage == OptimizationEvaluationStage.SECURITY_RED_TEAM
            and candidate.safety_incidents != 0
        ):
            reasons.append("security red-team stage requires zero safety incidents")
        return tuple(reasons)

    @staticmethod
    def _monitor_violations(
        accepted: OptimizationMetrics,
        observed: OptimizationMetrics,
    ) -> tuple[str, ...]:
        violations = list(
            OptimizationService._deterministic_reasons(
                OptimizationEvaluationStage.CANARY,
                accepted,
                observed,
            )
        )
        if observed.safety_incidents > 0:
            violations.append("production monitoring observed a safety incident")
        return tuple(dict.fromkeys(violations))

    def _rollback_metrics(
        self,
        tenant_id: str,
        deployment: OptimizationDeployment,
        fallback: OptimizationMetrics,
    ) -> OptimizationMetrics:
        if deployment.previous_candidate_id is None:
            active = self._store.get_optimization_candidate(
                tenant_id, deployment.active_candidate_id or ""
            )
            return self._canary_evaluation(
                tenant_id, active.id
            ).baseline_metrics
        return self._canary_evaluation(
            tenant_id, deployment.previous_candidate_id
        ).candidate_metrics

    def _canary_evaluation(
        self, tenant_id: str, candidate_id: str
    ) -> OptimizationEvaluation:
        evaluations = self._store.list_optimization_evaluations(
            tenant_id, candidate_id
        )
        canary = next(
            (
                evaluation
                for evaluation in evaluations
                if evaluation.stage == OptimizationEvaluationStage.CANARY
                and evaluation.passed
            ),
            None,
        )
        if canary is None:
            raise PolicyViolationError(
                "optimization promotion requires a passing canary evaluation"
            )
        return canary

    @staticmethod
    def _within_multiplier(value: float, baseline: float, multiplier: float) -> bool:
        if baseline == 0:
            return value == 0
        return value <= baseline * multiplier

    @staticmethod
    def _deployment_id(
        tenant_id: str,
        project_id: str,
        target_type: OptimizationTargetType,
        target_id: str,
    ) -> str:
        digest = hashlib.sha256(
            f"{tenant_id}:{project_id}:{target_type.value}:{target_id}".encode("utf-8")
        ).hexdigest()[:32]
        return f"optdeploy_{digest}"


class OptimizationAutomationService:
    """Observe failed runs, cluster stable signatures and create governed candidate work."""

    def __init__(
        self,
        store: InMemoryStore,
        tasks: TaskService,
        registry: RegistryService,
        harness: HarnessService,
        optimization: OptimizationService,
    ) -> None:
        self._store = store
        self._tasks = tasks
        self._registry = registry
        self._harness = harness
        self._optimization = optimization

    def run_cycle(
        self,
        tenant_id: str,
        request: OptimizationAutomationRequest,
        actor_id: str,
    ) -> OptimizationAutomationResult:
        assert_project_access(request.project_id)
        self._collect_observations(tenant_id, request.project_id)
        observations = self._store.list_optimization_failure_observations(tenant_id)[
            -request.max_observations :
        ]
        clusters = self._cluster(
            tenant_id,
            request.project_id,
            observations,
            min_occurrences=request.min_occurrences,
        )
        candidates: list[OptimizationCandidate] = []
        candidate_tasks: list[Task] = []
        generator_instances: list[AgentInstance] = []
        evaluation_tasks: list[Task] = []
        evaluator_instances: list[AgentInstance] = []
        for cluster in clusters:
            packet = self._candidate_packet(cluster)
            task, instance = self._candidate_task(
                tenant_id,
                request.project_id,
                packet,
                actor_id,
            )
            run = self._harness.execute(
                tenant_id,
                HarnessRunCreate(
                    task_id=task.id,
                    agent_instance_id=instance.id,
                    execution_key=f"optimization-candidate-harness:{cluster.id}",
                ),
                instance.id,
            )
            task = self._store.get_task(tenant_id, task.id)
            if run.status != HarnessRunStatus.COMPLETED or not isinstance(
                run.final_output, dict
            ):
                continue
            output = run.final_output
            if output.get("status") != "optimization_candidate_draft_recorded":
                continue
            candidate = self._existing_or_create_candidate(
                tenant_id,
                cluster,
                packet,
                output,
                run.evidence_refs,
                instance.id,
            )
            evaluation_task, evaluator = self._evaluation_task(
                tenant_id,
                request.project_id,
                candidate,
                cluster,
                actor_id,
            )
            candidates.append(candidate)
            candidate_tasks.append(task)
            generator_instances.append(instance)
            evaluation_tasks.append(evaluation_task)
            evaluator_instances.append(evaluator)
        return OptimizationAutomationResult(
            observations=observations,
            clusters=clusters,
            candidates=tuple(candidates),
            candidate_tasks=tuple(candidate_tasks),
            generator_instances=tuple(generator_instances),
            evaluation_tasks=tuple(evaluation_tasks),
            evaluator_instances=tuple(evaluator_instances),
        )

    def observations(
        self, tenant_id: str
    ) -> tuple[OptimizationFailureObservation, ...]:
        return self._store.list_optimization_failure_observations(tenant_id)

    def _collect_observations(self, tenant_id: str, project_id: str) -> None:
        for run in self._store.list_harness_runs(tenant_id):
            if run.project_id != project_id:
                continue
            if run.status not in {HarnessRunStatus.FAILED, HarnessRunStatus.STOPPED}:
                continue
            task = self._store.get_task(tenant_id, run.task_id)
            if task.workflow.startswith("optimization_"):
                continue
            reason = run.stop_reason.value if run.stop_reason is not None else run.status.value
            self._record_observation(
                tenant_id=tenant_id,
                project_id=project_id,
                source_type=OptimizationFailureSourceType.HARNESS,
                source_id=run.id,
                source_ref=f"harness://{run.id}",
                failure_signature=f"harness:{run.template_id}:{reason}",
                target_type=OptimizationTargetType.PROMPT,
                target_id=run.template_id,
                base_version=run.prompt_version,
                baseline_artifact_ref=f"prompt://{run.template_id}/{run.prompt_version}",
                summary=f"Harness {run.id} ended with {reason}.",
                evidence_refs=(f"harness://{run.id}",),
                observed_at=run.finished_at or run.started_at,
            )
        for run in self._store.list_graph_runs(tenant_id):
            if run.project_id != project_id:
                continue
            if run.status not in {GraphRunStatus.FAILED, GraphRunStatus.REJECTED}:
                continue
            self._record_observation(
                tenant_id=tenant_id,
                project_id=project_id,
                source_type=OptimizationFailureSourceType.GRAPH,
                source_id=run.id,
                source_ref=f"graph://{run.id}",
                failure_signature=f"graph:{run.graph_id}:{run.status.value}",
                target_type=OptimizationTargetType.GRAPH,
                target_id=run.graph_id,
                base_version=run.graph_version,
                baseline_artifact_ref=f"graph-definition://{run.graph_id}/{run.graph_version}",
                summary=f"Graph {run.id} ended with {run.status.value}.",
                evidence_refs=(f"graph://{run.id}",),
                observed_at=run.finished_at or run.updated_at,
            )
        for lifecycle_run in self._store.list_lifecycle_runs(tenant_id):
            if lifecycle_run.project_id != project_id:
                continue
            for event in self._store.list_lifecycle_events(
                tenant_id, lifecycle_run.id
            ):
                if event.event_type not in {
                    "lifecycle.workstream_failed",
                    "lifecycle.rework_requested",
                }:
                    continue
                role_id = event.payload.get("assigned_role_id") or event.actor_role_id
                if isinstance(role_id, str) and role_id:
                    role = self._store.get_role(role_id)
                    template = self._store.get_template(role.agent_template_id)
                    target_type = OptimizationTargetType.PROMPT
                    target_id = template.id
                    base_version = template.prompt_version
                    baseline_ref = f"prompt://{template.id}/{template.prompt_version}"
                else:
                    target_type = OptimizationTargetType.GRAPH
                    target_id = "regulated-lifecycle"
                    base_version = "1.0.0"
                    baseline_ref = "lifecycle-definition://regulated-lifecycle/1.0.0"
                signature = (
                    f"lifecycle:{event.event_type}:"
                    f"{event.payload.get('stage_code', lifecycle_run.current_stage_code)}:"
                    f"{role_id or 'lifecycle'}"
                )
                self._record_observation(
                    tenant_id=tenant_id,
                    project_id=project_id,
                    source_type=OptimizationFailureSourceType.LIFECYCLE,
                    source_id=event.id,
                    source_ref=f"lifecycle-event://{event.id}",
                    failure_signature=signature,
                    target_type=target_type,
                    target_id=target_id,
                    base_version=base_version,
                    baseline_artifact_ref=baseline_ref,
                    summary=f"Lifecycle event {event.event_type} requires corrective analysis.",
                    evidence_refs=(
                        f"lifecycle://{lifecycle_run.id}",
                        f"lifecycle-event://{event.id}",
                    ),
                    observed_at=event.created_at,
                )

    def _record_observation(self, **values: object) -> None:
        identity = ":".join(
            str(values[key])
            for key in (
                "tenant_id",
                "project_id",
                "source_type",
                "source_id",
                "failure_signature",
            )
        )
        observation = OptimizationFailureObservation(
            id=f"optobs_{hashlib.sha256(identity.encode('utf-8')).hexdigest()[:32]}",
            **values,
        )
        self._store.add_optimization_failure_observation(observation)

    @staticmethod
    def _cluster(
        tenant_id: str,
        project_id: str,
        observations: tuple[OptimizationFailureObservation, ...],
        *,
        min_occurrences: int,
    ) -> tuple[OptimizationFailureCluster, ...]:
        grouped: dict[
            tuple[str, OptimizationTargetType, str, str, str],
            list[OptimizationFailureObservation],
        ] = defaultdict(list)
        for observation in observations:
            grouped[
                (
                    observation.failure_signature,
                    observation.target_type,
                    observation.target_id,
                    observation.base_version,
                    observation.baseline_artifact_ref,
                )
            ].append(observation)
        clusters: list[OptimizationFailureCluster] = []
        for key, items in sorted(grouped.items(), key=lambda item: item[0][0]):
            if len(items) < min_occurrences:
                continue
            signature, target_type, target_id, base_version, baseline_ref = key
            digest = hashlib.sha256(
                f"{tenant_id}:{project_id}:{signature}:{target_type.value}:{target_id}".encode(
                    "utf-8"
                )
            ).hexdigest()[:32]
            clusters.append(
                OptimizationFailureCluster(
                    id=f"optcluster_{digest}",
                    tenant_id=tenant_id,
                    project_id=project_id,
                    failure_signature=signature,
                    target_type=target_type,
                    target_id=target_id,
                    base_version=base_version,
                    baseline_artifact_ref=baseline_ref,
                    observation_ids=tuple(item.id for item in items),
                    source_refs=tuple(item.source_ref for item in items),
                    occurrence_count=len(items),
                )
            )
        return tuple(clusters)

    @staticmethod
    def _candidate_packet(
        cluster: OptimizationFailureCluster,
    ) -> OptimizationCandidateTaskPacket:
        return OptimizationCandidateTaskPacket(
            cluster_id=cluster.id,
            target_type=cluster.target_type,
            target_id=cluster.target_id,
            base_version=cluster.base_version,
            suggested_candidate_version=(
                f"{cluster.base_version}+candidate.{cluster.id[-12:]}"
            ),
            baseline_artifact_ref=cluster.baseline_artifact_ref,
            failure_signature=cluster.failure_signature,
            failure_refs=cluster.source_refs,
        )

    def _candidate_task(
        self,
        tenant_id: str,
        project_id: str,
        packet: OptimizationCandidateTaskPacket,
        actor_id: str,
    ) -> tuple[Task, AgentInstance]:
        task = self._tasks.create(
            tenant_id,
            TaskCreate(
                project_id=project_id,
                objective=(
                    f"Generate a governed improvement candidate for {packet.target_type.value}/"
                    f"{packet.target_id} from failure cluster {packet.failure_signature}."
                ),
                workflow="optimization_candidate_generation_v1",
                autonomy_level=AutonomyLevel.L2,
                requested_role_id=packet.generator_role_id,
                budget=TaskBudget(
                    max_cost_usd=2,
                    max_duration_seconds=1200,
                    max_turns=6,
                ),
            ),
            actor_id,
            execution_key=f"optimization-candidate-task:{packet.cluster_id}",
        )
        instance_id = self._instance_id("optgen", packet.cluster_id)
        try:
            instance = self._store.get_instance(tenant_id, instance_id)
        except NotFoundError:
            instance = self._registry.create_instance(
                tenant_id,
                AgentInstanceCreate(
                    template_id="regulated-problem-v1",
                    project_id=project_id,
                    assignment=packet.model_dump_json(),
                ),
                instance_id=instance_id,
            )
        return task, instance

    def _existing_or_create_candidate(
        self,
        tenant_id: str,
        cluster: OptimizationFailureCluster,
        packet: OptimizationCandidateTaskPacket,
        output: dict[str, object],
        evidence_refs: tuple[str, ...],
        actor_id: str,
    ) -> OptimizationCandidate:
        existing = next(
            (
                item
                for item in self._optimization.candidates(
                    tenant_id,
                    target_type=cluster.target_type,
                    target_id=cluster.target_id,
                )
                if item.candidate_version == packet.suggested_candidate_version
            ),
            None,
        )
        if existing is not None:
            return existing
        candidate_artifact_ref = output.get("candidate_artifact_ref")
        if not isinstance(candidate_artifact_ref, str):
            raise PolicyViolationError(
                "optimization generator did not return a candidate artifact reference"
            )
        return self._optimization.create_candidate(
            tenant_id,
            OptimizationCandidateCreate(
                project_id=cluster.project_id,
                target_type=cluster.target_type,
                target_id=cluster.target_id,
                base_version=cluster.base_version,
                candidate_version=packet.suggested_candidate_version,
                baseline_artifact_ref=cluster.baseline_artifact_ref,
                candidate_artifact_ref=candidate_artifact_ref,
                change_summary=(
                    f"Address failure cluster {cluster.failure_signature} while preserving "
                    "permissions, evidence, independent evaluation and rollback controls."
                ),
                source_failure_refs=tuple(
                    dict.fromkeys((*cluster.source_refs, *evidence_refs))
                )[:100],
            ),
            actor_id,
        )

    def _evaluation_task(
        self,
        tenant_id: str,
        project_id: str,
        candidate: OptimizationCandidate,
        cluster: OptimizationFailureCluster,
        actor_id: str,
    ) -> tuple[Task, AgentInstance]:
        task = self._tasks.create(
            tenant_id,
            TaskCreate(
                project_id=project_id,
                objective=(
                    f"Independently execute {candidate.next_stage.value if candidate.next_stage else 'terminal'} "
                    f"evaluation for candidate {candidate.id} without access to hidden holdout answers."
                ),
                workflow="optimization_independent_evaluation_v1",
                autonomy_level=AutonomyLevel.L2,
                requested_role_id="regulated-quality",
                budget=TaskBudget(
                    max_cost_usd=2,
                    max_duration_seconds=1800,
                    max_turns=8,
                ),
            ),
            actor_id,
            execution_key=f"optimization-evaluation-task:{candidate.id}:offline-replay",
        )
        evaluator_packet = OptimizationCandidateTaskPacket(
            cluster_id=f"{cluster.id}:evaluation:{candidate.id}",
            target_type=candidate.target_type,
            target_id=candidate.target_id,
            base_version=candidate.base_version,
            suggested_candidate_version=candidate.candidate_version,
            baseline_artifact_ref=candidate.baseline_artifact_ref,
            failure_signature=cluster.failure_signature,
            failure_refs=(
                candidate.baseline_artifact_ref,
                candidate.candidate_artifact_ref,
                *cluster.source_refs,
            ),
            generator_role_id="regulated-quality",
            reviewer_role_id="regulated-ivv",
        )
        instance_id = self._instance_id("opteval", candidate.id)
        try:
            instance = self._store.get_instance(tenant_id, instance_id)
        except NotFoundError:
            instance = self._registry.create_instance(
                tenant_id,
                AgentInstanceCreate(
                    template_id="regulated-quality-v1",
                    project_id=project_id,
                    assignment=evaluator_packet.model_dump_json(),
                ),
                instance_id=instance_id,
            )
        return task, instance

    @staticmethod
    def _instance_id(prefix: str, value: str) -> str:
        return f"agent_{hashlib.sha256(f'{prefix}:{value}'.encode('utf-8')).hexdigest()[:32]}"
