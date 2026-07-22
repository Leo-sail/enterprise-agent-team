from __future__ import annotations

from typing import Any

from .domain import (
    AgentInstance,
    AgentInstanceStatus,
    ApprovalDecision,
    DeliveryGraphState,
    GraphApproval,
    GraphCheckpoint,
    GraphDefinition,
    GraphEvent,
    GraphNodeExecution,
    GraphNodeName,
    GraphResume,
    GraphRun,
    GraphRunCreate,
    GraphRunStatus,
    IntentType,
    ReviewDecision,
    Task,
    TaskStatus,
    ToolExecutionLedgerEntry,
    new_id,
    utc_now,
)
from .errors import ConflictError, DomainError, PolicyViolationError
from .graph_gateway import DeliveryGraphGateway, GraphNodeContext
from .harness import PromptCompiler
from .model_routing import ModelRoutingService
from .project_isolation import assert_same_project
from .state_machine import TaskStateMachine
from .store import InMemoryStore
from .tool_gateway import ToolExecutionContext, ToolRegistry, canonical_sha256


DELIVERY_GRAPH = GraphDefinition(
    id="regulated-delivery-graph",
    version="1.0.0",
    nodes=(
        GraphNodeName.PLANNER,
        GraphNodeName.WORKER,
        GraphNodeName.REVIEWER,
        GraphNodeName.APPROVAL,
        GraphNodeName.FINALIZE,
        GraphNodeName.END,
    ),
    edges={
        "planner": ("worker",),
        "worker": ("reviewer",),
        "reviewer": ("planner", "approval"),
        "approval": ("finalize", "end"),
        "finalize": ("end",),
        "end": (),
    },
    max_revisions=2,
)

NODE_TEMPLATES = {
    GraphNodeName.PLANNER: "solution-planner-v1",
    GraphNodeName.WORKER: "engineering-worker-v1",
    GraphNodeName.REVIEWER: "independent-reviewer-v1",
}

NODE_INTENTS = {
    GraphNodeName.PLANNER: IntentType.ARCHITECTURE,
    GraphNodeName.WORKER: IntentType.CODE_GENERATION,
    GraphNodeName.REVIEWER: IntentType.CODE_REVIEW,
}


class DeliveryGraphService:
    def __init__(
        self,
        store: InMemoryStore,
        tools: ToolRegistry,
        routing: ModelRoutingService,
        gateway: DeliveryGraphGateway,
        prompt_compiler: PromptCompiler,
    ) -> None:
        self._store = store
        self._tools = tools
        self._routing = routing
        self._gateway = gateway
        self._prompt_compiler = prompt_compiler

    def definitions(self) -> tuple[GraphDefinition, ...]:
        return (DELIVERY_GRAPH,)

    def get(self, tenant_id: str, run_id: str) -> GraphRun:
        return self._store.get_graph_run(tenant_id, run_id)

    def events(self, tenant_id: str, run_id: str) -> tuple[GraphEvent, ...]:
        return self._store.list_graph_events(tenant_id, run_id)

    def checkpoints(self, tenant_id: str, run_id: str) -> tuple[GraphCheckpoint, ...]:
        return self._store.list_graph_checkpoints(tenant_id, run_id)

    def node_executions(
        self, tenant_id: str, run_id: str
    ) -> tuple[GraphNodeExecution, ...]:
        return self._store.list_graph_node_executions(tenant_id, run_id)

    def tool_ledger(
        self, tenant_id: str, run_id: str
    ) -> tuple[ToolExecutionLedgerEntry, ...]:
        self._store.get_graph_run(tenant_id, run_id)
        return self._store.list_tool_execution_ledger(tenant_id, run_id)

    def start(
        self,
        tenant_id: str,
        request: GraphRunCreate,
        requested_by: str,
    ) -> GraphRun:
        if request.execution_key is not None:
            existing = self._store.find_graph_run_by_execution_key(
                tenant_id, request.execution_key
            )
            if existing is not None:
                if existing.task_id != request.task_id:
                    raise ConflictError(
                        "graph execution key was reused for a different command"
                    )
                if existing.status == GraphRunStatus.RUNNING:
                    return self._drive(existing, request.max_nodes_per_attempt)
                return existing
        task = self._store.get_task(tenant_id, request.task_id)
        if task.status != TaskStatus.QUEUED:
            raise PolicyViolationError(f"new Graph runs require a queued task: {task.status}")
        if request.max_revisions > DELIVERY_GRAPH.max_revisions:
            raise PolicyViolationError(
                f"requested revision limit exceeds Graph policy: {DELIVERY_GRAPH.max_revisions}"
            )
        instances, node_models, route_evidence = self._prepare_agents(task)
        if instances[GraphNodeName.WORKER].id == instances[GraphNodeName.REVIEWER].id:
            raise PolicyViolationError("Worker and Reviewer must be separate Agent instances")
        run = GraphRun(
            id=new_id("graph"),
            tenant_id=tenant_id,
            project_id=task.project_id,
            task_id=task.id,
            graph_id=DELIVERY_GRAPH.id,
            graph_version=DELIVERY_GRAPH.version,
            execution_key=request.execution_key,
            state=DeliveryGraphState(
                objective=task.objective,
                max_revisions=request.max_revisions,
            ),
            agent_instance_ids={node.value: instance.id for node, instance in instances.items()},
            node_models={node.value: model_id for node, model_id in node_models.items()},
            node_route_evidence=route_evidence,
        )
        run = self._store.add_graph_run(run)
        self._transition_task(task, TaskStatus.RUNNING, f"graph:{run.id}", "Graph run started", run.id)
        self._event(
            run,
            "graph.started",
            requested_by,
            {
                "graph_id": run.graph_id,
                "project_id": run.project_id,
                "execution_key": run.execution_key,
                "graph_version": run.graph_version,
                "agent_instance_ids": run.agent_instance_ids,
                "node_models": run.node_models,
                "node_route_evidence": run.node_route_evidence,
                "max_revisions": request.max_revisions,
            },
        )
        return self._drive(run, request.max_nodes_per_attempt)

    def resume(
        self,
        tenant_id: str,
        run_id: str,
        request: GraphResume,
        actor_id: str,
    ) -> GraphRun:
        run = self._store.get_graph_run(tenant_id, run_id)
        if (
            request.execution_key is not None
            and run.last_resume_execution_key == request.execution_key
        ):
            if run.status == GraphRunStatus.RUNNING:
                return self._drive(run, request.max_nodes_per_attempt)
            return run
        if run.status != GraphRunStatus.PAUSED:
            raise PolicyViolationError(f"only paused Graph runs can resume: {run.status}")
        if request.execution_key is not None:
            claimed = self._store.find_graph_run_by_execution_key(
                tenant_id, request.execution_key
            )
            if claimed is not None and claimed.id != run.id:
                raise ConflictError(
                    "graph resume execution key was reused for a different run"
                )
        resume_keys = run.resume_execution_keys
        if request.execution_key is not None:
            resume_keys = (*resume_keys, request.execution_key)
        run = self._save_run(
            run,
            status=GraphRunStatus.RUNNING,
            last_resume_execution_key=request.execution_key,
            resume_execution_keys=resume_keys,
            updated_at=utc_now(),
        )
        self._event(
            run,
            "graph.resumed",
            actor_id,
            {
                "checkpoint_id": run.current_checkpoint_id,
                "node": run.current_node,
                "execution_key": request.execution_key,
            },
        )
        return self._drive(run, request.max_nodes_per_attempt)

    def approve(
        self,
        tenant_id: str,
        run_id: str,
        request: GraphApproval,
    ) -> GraphRun:
        run = self._store.get_graph_run(tenant_id, run_id)
        if run.status != GraphRunStatus.WAITING_APPROVAL or run.current_node != GraphNodeName.APPROVAL:
            raise PolicyViolationError("Graph run is not waiting at the approval node")
        if request.approver_id in run.agent_instance_ids.values():
            raise PolicyViolationError("an authoring or reviewing Agent cannot provide human approval")
        task = self._store.get_task(tenant_id, run.task_id)
        if request.decision == ApprovalDecision.REJECT:
            state = run.state.model_copy(update={"approval_reason": request.reason})
            run = self._save_run(
                run,
                status=GraphRunStatus.REJECTED,
                current_node=GraphNodeName.END,
                state=state,
                updated_at=utc_now(),
                finished_at=utc_now(),
            )
            run = self._checkpoint(run, GraphNodeName.APPROVAL)
            self._event(
                run,
                "approval.rejected",
                request.approver_id,
                {"reason": request.reason},
            )
            self._transition_task(
                task,
                TaskStatus.REJECTED,
                request.approver_id,
                request.reason,
                run.id,
            )
            return run

        state = run.state.model_copy(update={"approval_reason": request.reason})
        run = self._save_run(
            run,
            status=GraphRunStatus.RUNNING,
            current_node=GraphNodeName.FINALIZE,
            state=state,
            updated_at=utc_now(),
        )
        run = self._checkpoint(run, GraphNodeName.APPROVAL)
        self._event(
            run,
            "approval.approved",
            request.approver_id,
            {"reason": request.reason},
        )
        self._transition_task(
            task,
            TaskStatus.RUNNING,
            request.approver_id,
            "Human approval granted",
            run.id,
        )
        return self._drive(run, 1)

    def _prepare_agents(
        self, task: Task
    ) -> tuple[
        dict[GraphNodeName, AgentInstance],
        dict[GraphNodeName, str],
        dict[str, dict[str, Any]],
    ]:
        instances: dict[GraphNodeName, AgentInstance] = {}
        models: dict[GraphNodeName, str] = {}
        route_evidence: dict[str, dict[str, Any]] = {}
        for node, template_id in NODE_TEMPLATES.items():
            template = self._store.get_template(template_id)
            if not template.active:
                raise PolicyViolationError(f"Graph Agent Template is inactive: {template_id}")
            self._tools.ensure_registered(template.tools)
            route = self._routing.route_intent(task.tenant_id, NODE_INTENTS[node])
            models[node] = route.selected_model_id
            route_evidence[node.value] = route.model_dump(mode="json")
            instance = AgentInstance(
                id=new_id("agent"),
                tenant_id=task.tenant_id,
                template_id=template.id,
                role_id=template.role_id,
                project_id=task.project_id,
                assignment=f"Execute {node.value} for Graph task {task.id}",
                status=AgentInstanceStatus.ACTIVE,
            )
            instances[node] = self._store.add_instance(instance)
        return instances, models, route_evidence

    def _drive(self, run: GraphRun, max_nodes: int) -> GraphRun:
        try:
            for _ in range(max_nodes):
                if run.current_node in NODE_TEMPLATES:
                    executed_node = run.current_node
                    state = self._execute_agent_node(run, executed_node)
                    next_node, state = self._route_after_node(executed_node, state)
                    run = self._save_run(
                        run,
                        state=state,
                        current_node=next_node,
                        executed_nodes=run.executed_nodes + 1,
                        updated_at=utc_now(),
                    )
                    run = self._checkpoint(run, executed_node)
                    if next_node == GraphNodeName.END:
                        return self._fail(run, "Independent review revision limit was exhausted")
                    if next_node == GraphNodeName.APPROVAL:
                        return self._wait_for_approval(run)
                    continue
                if run.current_node == GraphNodeName.FINALIZE:
                    return self._finalize(run)
                raise PolicyViolationError(f"Graph cannot execute node: {run.current_node}")
            run = self._save_run(
                run,
                status=GraphRunStatus.PAUSED,
                updated_at=utc_now(),
            )
            self._event(
                run,
                "graph.paused",
                f"graph:{run.id}",
                {"checkpoint_id": run.current_checkpoint_id, "next_node": run.current_node},
            )
            return run
        except DomainError as error:
            return self._fail(run, str(error))
        except Exception:
            return self._fail(run, "Unexpected internal Graph execution error")

    def _execute_agent_node(
        self, run: GraphRun, node: GraphNodeName
    ) -> DeliveryGraphState:
        task = self._store.get_task(run.tenant_id, run.task_id)
        instance = self._store.get_instance(run.tenant_id, run.agent_instance_ids[node.value])
        assert_same_project(run.project_id, task.project_id, instance.project_id)
        template = self._store.get_template(instance.template_id)
        model_id = run.node_models[node.value]
        compiled = self._prompt_compiler.compile(task, template, instance.assignment)
        decision = self._gateway.decide(
            GraphNodeContext(
                task=task,
                graph_run_id=run.id,
                node_name=node,
                state=run.state,
                instance=instance,
                template=template,
                model_id=model_id,
            )
        )
        registered = self._tools.get(decision.tool_id)
        action_index = run.executed_nodes + 1
        tool_execution_key = (
            f"graph:{run.id}:action:{action_index}:node:{node.value}:"
            f"tool:{registered.id}:version:{registered.version}"
        )
        input_sha256 = canonical_sha256(decision.arguments)
        existing_execution = self._store.find_graph_node_execution_by_tool_key(
            run.tenant_id,
            run.id,
            tool_execution_key,
        )
        if existing_execution is not None:
            if (
                existing_execution.tool_id != decision.tool_id
                or existing_execution.input_sha256 != input_sha256
            ):
                raise ConflictError(
                    "graph action execution key was reused for different tool input"
                )
            return self._apply_partial_state(
                run.state, node, existing_execution.output
            )
        definition, output = self._tools.execute(
            ToolExecutionContext(
                tenant_id=run.tenant_id,
                run_id=run.id,
                task=task,
                template=template,
            ),
            decision.tool_id,
            decision.arguments,
            execution_key=tool_execution_key,
        )
        prior_executions = self._store.list_graph_node_executions(run.tenant_id, run.id)
        attempt = 1 + sum(item.node_name == node for item in prior_executions)
        execution = GraphNodeExecution(
            id=new_id("graphnode"),
            graph_run_id=run.id,
            task_id=task.id,
            tenant_id=run.tenant_id,
            project_id=run.project_id,
            node_name=node,
            attempt=attempt,
            agent_instance_id=instance.id,
            agent_template_id=template.id,
            role_id=template.role_id,
            model_id=model_id,
            prompt_version=template.prompt_version,
            prompt_sha256=compiled.sha256,
            action_index=action_index,
            tool_execution_key=tool_execution_key,
            tool_id=definition.id,
            input_sha256=input_sha256,
            output=output,
            output_sha256=canonical_sha256(output),
        )
        self._store.add_graph_node_execution(execution)
        self._event(
            run,
            "graph.node_completed",
            instance.id,
            {
                "node": node,
                "attempt": attempt,
                "agent_instance_id": instance.id,
                "agent_template_id": template.id,
                "role_id": template.role_id,
                "model_id": model_id,
                "prompt_version": template.prompt_version,
                "prompt_sha256": compiled.sha256,
                "tool_id": definition.id,
                "tool_execution_key": tool_execution_key,
                "input_sha256": execution.input_sha256,
                "output_sha256": execution.output_sha256,
                "rationale": decision.rationale,
            },
        )
        return self._apply_partial_state(run.state, node, output)

    def _apply_partial_state(
        self,
        state: DeliveryGraphState,
        node: GraphNodeName,
        output: dict[str, Any],
    ) -> DeliveryGraphState:
        if node == GraphNodeName.PLANNER:
            artifact_ref = str(output["artifact_ref"])
            return state.model_copy(
                update={
                    "plan": output["plan"],
                    "plan_artifact_ref": artifact_ref,
                    "artifacts": (*state.artifacts, artifact_ref),
                }
            )
        if node == GraphNodeName.WORKER:
            artifact_ref = str(output["artifact_ref"])
            return state.model_copy(
                update={
                    "work_result": output["work_result"],
                    "work_artifact_ref": artifact_ref,
                    "artifacts": (*state.artifacts, artifact_ref),
                }
            )
        try:
            decision = ReviewDecision(str(output["decision"]))
        except (KeyError, ValueError) as error:
            raise PolicyViolationError("Reviewer returned an invalid finite decision") from error
        return state.model_copy(
            update={
                "review_decision": decision,
                "review_issues": tuple(str(item) for item in output.get("issues", ())),
            }
        )

    def _route_after_node(
        self,
        node: GraphNodeName,
        state: DeliveryGraphState,
    ) -> tuple[GraphNodeName, DeliveryGraphState]:
        if node == GraphNodeName.PLANNER:
            return GraphNodeName.WORKER, state
        if node == GraphNodeName.WORKER:
            return GraphNodeName.REVIEWER, state
        if state.review_decision in {ReviewDecision.PASS, ReviewDecision.ESCALATE}:
            return GraphNodeName.APPROVAL, state
        if state.revision_count >= state.max_revisions:
            return GraphNodeName.END, state
        revised = state.model_copy(update={"revision_count": state.revision_count + 1})
        return GraphNodeName.PLANNER, revised

    def _wait_for_approval(self, run: GraphRun) -> GraphRun:
        state = run.state
        reason = (
            "Independent review escalated the artifact"
            if state.review_decision == ReviewDecision.ESCALATE
            else "Independent review passed; accountable human approval is required"
        )
        run = self._save_run(
            run,
            status=GraphRunStatus.WAITING_APPROVAL,
            state=state.model_copy(update={"approval_reason": reason}),
            updated_at=utc_now(),
        )
        self._event(
            run,
            "approval.requested",
            f"graph:{run.id}",
            {"reason": reason, "review_decision": state.review_decision},
        )
        task = self._store.get_task(run.tenant_id, run.task_id)
        self._transition_task(
            task,
            TaskStatus.WAITING_APPROVAL,
            f"graph:{run.id}",
            reason,
            run.id,
        )
        return run

    def _finalize(self, run: GraphRun) -> GraphRun:
        state = run.state
        if state.review_decision not in {ReviewDecision.PASS, ReviewDecision.ESCALATE}:
            return self._fail(run, "Only a passed or human-approved escalation can be finalized")
        final_output = {
            "status": (
                "approved_after_escalation"
                if state.review_decision == ReviewDecision.ESCALATE
                else "approved_delivery_artifact"
            ),
            "plan_artifact_ref": state.plan_artifact_ref,
            "work_artifact_ref": state.work_artifact_ref,
            "revision_count": state.revision_count,
            "approval_reason": state.approval_reason,
        }
        state = state.model_copy(update={"final_output": final_output})
        run = self._save_run(
            run,
            status=GraphRunStatus.COMPLETED,
            current_node=GraphNodeName.END,
            state=state,
            executed_nodes=run.executed_nodes + 1,
            updated_at=utc_now(),
            finished_at=utc_now(),
        )
        run = self._checkpoint(run, GraphNodeName.FINALIZE)
        self._event(
            run,
            "graph.completed",
            f"graph:{run.id}",
            {"final_output": final_output},
        )
        task = self._store.get_task(run.tenant_id, run.task_id)
        task = self._transition_task(
            task,
            TaskStatus.REVIEWING,
            f"graph:{run.id}",
            "Approved artifact entered final controlled review",
            run.id,
        )
        self._transition_task(
            task,
            TaskStatus.COMPLETED,
            f"graph:{run.id}",
            "Independent review and human approval completed",
            run.id,
        )
        return run

    def _fail(self, run: GraphRun, detail: str) -> GraphRun:
        current = self._store.get_graph_run(run.tenant_id, run.id)
        if current.status in {GraphRunStatus.COMPLETED, GraphRunStatus.REJECTED}:
            return current
        run = self._save_run(
            current,
            status=GraphRunStatus.FAILED,
            current_node=GraphNodeName.END,
            updated_at=utc_now(),
            finished_at=utc_now(),
        )
        self._event(
            run,
            "graph.failed",
            f"graph:{run.id}",
            {"detail": detail},
        )
        task = self._store.get_task(run.tenant_id, run.task_id)
        if task.status == TaskStatus.RUNNING:
            self._transition_task(
                task,
                TaskStatus.FAILED,
                f"graph:{run.id}",
                detail,
                run.id,
            )
        return run

    def _checkpoint(self, run: GraphRun, node: GraphNodeName) -> GraphRun:
        state_hash = canonical_sha256(run.state.model_dump(mode="json"))
        checkpoint = GraphCheckpoint(
            id=new_id("graphcheckpoint"),
            graph_run_id=run.id,
            task_id=run.task_id,
            tenant_id=run.tenant_id,
            project_id=run.project_id,
            graph_version=run.graph_version,
            node_name=node,
            state=run.state,
            state_sha256=state_hash,
        )
        self._store.add_graph_checkpoint(checkpoint)
        run = self._save_run(run, current_checkpoint_id=checkpoint.id, updated_at=utc_now())
        self._event(
            run,
            "graph.checkpoint_saved",
            f"graph:{run.id}",
            {"checkpoint_id": checkpoint.id, "node": node, "state_sha256": state_hash},
        )
        return run

    def _event(
        self,
        run: GraphRun,
        event_type: str,
        actor_id: str,
        payload: dict[str, Any],
    ) -> GraphEvent:
        return self._store.append_graph_event(
            run.tenant_id,
            run.id,
            event_type=event_type,
            actor_id=actor_id,
            payload=payload,
        )

    def _save_run(self, run: GraphRun, **changes: Any) -> GraphRun:
        updated = run.model_copy(update={**changes, "version": run.version + 1})
        return self._store.save_graph_run(updated, expected_version=run.version)

    def _transition_task(
        self,
        task: Task,
        target: TaskStatus,
        actor_id: str,
        reason: str,
        graph_run_id: str,
    ) -> Task:
        TaskStateMachine.ensure_allowed(task.status, target)
        updated = task.model_copy(
            update={
                "status": target,
                "version": task.version + 1,
                "updated_at": utc_now(),
            }
        )
        saved, _ = self._store.save_task_with_event(
            updated,
            expected_version=task.version,
            event_type="task.status_changed",
            actor_id=actor_id,
            payload={
                "from": task.status,
                "to": target,
                "reason": reason,
                "graph_run_id": graph_run_id,
            },
        )
        return saved
