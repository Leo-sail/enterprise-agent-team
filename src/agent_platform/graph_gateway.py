from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from .domain import (
    AgentInstance,
    AgentTemplate,
    DeliveryGraphState,
    GraphNodeName,
    Task,
)
from .errors import PolicyViolationError


@dataclass(frozen=True)
class GraphNodeContext:
    task: Task
    graph_run_id: str
    node_name: GraphNodeName
    state: DeliveryGraphState
    instance: AgentInstance
    template: AgentTemplate
    model_id: str


@dataclass(frozen=True)
class GraphNodeModelDecision:
    tool_id: str
    arguments: dict[str, Any]
    rationale: str
    cost_usd: float = 0


class DeliveryGraphGateway(Protocol):
    def decide(self, context: GraphNodeContext) -> GraphNodeModelDecision: ...


class RoutedDeliveryGraphGateway:
    def __init__(self, backends: Mapping[str, DeliveryGraphGateway]) -> None:
        self._backends = dict(backends)

    def decide(self, context: GraphNodeContext) -> GraphNodeModelDecision:
        backend = self._backends.get(context.model_id)
        if backend is None:
            raise PolicyViolationError(
                f"no Graph execution backend is registered for model: {context.model_id}"
            )
        return backend.decide(context)


class DeterministicDeliveryGraphGateway:
    """Development Graph gateway; production replaces each logical model backend."""

    def decide(self, context: GraphNodeContext) -> GraphNodeModelDecision:
        state = context.state
        if context.node_name == GraphNodeName.PLANNER:
            return GraphNodeModelDecision(
                tool_id="create-delivery-plan",
                arguments={
                    "objective": state.objective,
                    "review_issues": state.review_issues,
                },
                rationale="Create a bounded plan that carries all unresolved review issues.",
            )
        if context.node_name == GraphNodeName.WORKER:
            if state.plan is None or state.plan_artifact_ref is None:
                raise PolicyViolationError("Worker node requires a plan artifact")
            return GraphNodeModelDecision(
                tool_id="produce-work-artifact",
                arguments={
                    "objective": state.objective,
                    "plan": state.plan,
                    "plan_artifact_ref": state.plan_artifact_ref,
                    "review_issues": state.review_issues,
                    "revision_count": state.revision_count,
                },
                rationale="Produce or repair the work artifact from the controlled plan.",
            )
        if context.node_name == GraphNodeName.REVIEWER:
            if state.work_result is None or state.work_artifact_ref is None:
                raise PolicyViolationError("Reviewer node requires a work artifact")
            return GraphNodeModelDecision(
                tool_id="review-work-artifact",
                arguments={
                    "objective": state.objective,
                    "work_result": state.work_result,
                    "work_artifact_ref": state.work_artifact_ref,
                    "revision_count": state.revision_count,
                    "max_revisions": state.max_revisions,
                },
                rationale="Independently challenge the work artifact and return a finite decision.",
            )
        raise PolicyViolationError(f"Graph node is not model-driven: {context.node_name}")
