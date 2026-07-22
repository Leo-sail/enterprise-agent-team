from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from .domain import (
    IntentClassification,
    IntentType,
    WorkflowComposition,
    WorkflowCompositionCatalog,
    WorkflowDecisionRule,
    WorkflowRecommendation,
    WorkflowRecommendationRequest,
    WorkflowStagePlan,
)
from .errors import PolicyViolationError


_AUTO_WORKFLOW_REQUESTS = frozenset({"auto", "regulated_intake_v1"})
_INTERNAL_WORKFLOW_COMPOSITIONS = {
    "regulated_lifecycle_workstream_v1": "regulated-program-delivery-v1",
    "optimization_candidate_generation_v1": "controlled-optimization-v1",
    "optimization_independent_evaluation_v1": "controlled-optimization-v1",
}


class WorkflowCompositionService:
    """Loads a governed catalog and chooses a bounded nested workflow composition."""

    def __init__(self, catalog_path: Path) -> None:
        self._catalog_path = catalog_path
        self._catalog = self._load_catalog(catalog_path)
        self._by_id = {item.id: item for item in self._catalog.compositions}

    @property
    def source_sha256(self) -> str:
        return self._catalog.source_sha256

    def catalog(self) -> WorkflowCompositionCatalog:
        return self._catalog

    def composition(self, composition_id: str) -> WorkflowComposition:
        item = self._by_id.get(composition_id)
        if item is None:
            raise PolicyViolationError(
                f"unknown workflow composition: {composition_id}"
            )
        return item

    def recommend(
        self,
        request: WorkflowRecommendationRequest,
        intent: IntentClassification,
    ) -> WorkflowRecommendation:
        requested = (request.preferred_composition_id or "auto").strip()
        if requested not in _AUTO_WORKFLOW_REQUESTS:
            composition = self.composition(requested)
            return self._recommendation(
                composition,
                intent,
                selection_mode="explicit",
                reasons=(
                    f"The caller explicitly selected {composition.id}.",
                    "The selection remains subject to the composition's policy, evidence, and approval boundaries.",
                ),
            )

        composition, reasons = self._select_automatic(request.objective, intent)
        return self._recommendation(
            composition,
            intent,
            selection_mode="automatic",
            reasons=reasons,
        )

    def composition_for_internal_workflow(
        self, workflow: str
    ) -> WorkflowComposition | None:
        composition_id = _INTERNAL_WORKFLOW_COMPOSITIONS.get(workflow)
        return self.composition(composition_id) if composition_id else None

    def recommend_internal(
        self, workflow: str, intent: IntentClassification
    ) -> WorkflowRecommendation | None:
        composition = self.composition_for_internal_workflow(workflow)
        if composition is None:
            return None
        return self._recommendation(
            composition,
            intent,
            selection_mode="internal",
            reasons=(
                f"Internal workflow {workflow} is bound to {composition.id}.",
                "The internal workflow name is retained for execution compatibility; its governed composition is frozen separately.",
            ),
        )

    def _select_automatic(
        self,
        objective: str,
        intent: IntentClassification,
    ) -> tuple[WorkflowComposition, tuple[str, ...]]:
        normalized = objective.casefold()
        signal_matches: list[tuple[WorkflowComposition, tuple[str, ...]]] = []
        for composition in self._catalog.compositions:
            matches = tuple(
                signal
                for signal in composition.selection_signals
                if signal.casefold() in normalized
            )
            if matches:
                signal_matches.append((composition, matches))

        priority = (
            "security-assessment-v1",
            "incident-diagnosis-v1",
            "controlled-optimization-v1",
            "regulated-program-delivery-v1",
            "evidence-rag-v1",
            "engineering-change-v1",
            "architecture-design-v1",
            "conversational-assist-v1",
        )
        for composition_id in priority:
            candidate = next(
                (item for item in signal_matches if item[0].id == composition_id),
                None,
            )
            if candidate is not None:
                composition, matches = candidate
                return composition, (
                    f"Objective matched governed selection signals: {', '.join(matches)}.",
                    f"Intent classifier returned {intent.intent_type.value} at confidence {intent.confidence:.2f}.",
                )

        by_intent = {
            IntentType.COMPLEX_PROJECT: "regulated-program-delivery-v1",
            IntentType.CODE_GENERATION: "engineering-change-v1",
            IntentType.CODE_REVIEW: "engineering-change-v1",
            IntentType.TESTING: "engineering-change-v1",
            IntentType.SECURITY_REVIEW: "security-assessment-v1",
            IntentType.ARCHITECTURE: "architecture-design-v1",
            IntentType.DOCUMENTATION: "architecture-design-v1",
            IntentType.DATA_ANALYSIS: "evidence-rag-v1",
            IntentType.CONVERSATION: "conversational-assist-v1",
        }
        composition_id = by_intent.get(intent.intent_type, "architecture-design-v1")
        return self.composition(composition_id), (
            f"No high-priority selection signal matched; intent {intent.intent_type.value} selected the governed default.",
            f"Intent classifier confidence is {intent.confidence:.2f}; low-confidence selections remain reviewable before execution.",
        )

    def _recommendation(
        self,
        composition: WorkflowComposition,
        intent: IntentClassification,
        *,
        selection_mode: str,
        reasons: tuple[str, ...],
    ) -> WorkflowRecommendation:
        component_ids = {component.id for component in composition.components}
        nesting_order = tuple(
            component.id
            for component in sorted(
                composition.components,
                key=lambda item: (item.nesting_level, item.id),
            )
        )
        decision_rules = (
            WorkflowDecisionRule(
                id="minimal-composition",
                condition="The goal can be completed within one responsibility context and has no independent acceptance or irreversible side effect.",
                decision="Keep one bounded Harness Loop inside a deterministic Workflow and do not add role Agents or a cross-role Graph.",
                rationale="Additional Agents are justified by context, permission, safety, parallelism, or independent-review boundaries rather than role labels.",
            ),
            WorkflowDecisionRule(
                id="graph-boundary",
                condition="The work contains conditional cross-role state, controlled return paths, or multiple terminal outcomes.",
                decision="Represent those transitions in a finite Graph and require an explicit final output on every terminal branch.",
                rationale="Graph state belongs at workflow boundaries; local semantic retries remain inside each Harness.",
            ),
            WorkflowDecisionRule(
                id="parallel-join",
                condition="Two or more work units have disjoint write ownership and can be accepted independently.",
                decision="Allow Fan-out and merge only content-addressed Artifacts through a version, dependency, and conflict-aware Join.",
                rationale="Parallel text generation without isolated ownership and deterministic Join creates silent conflicts.",
            ),
            WorkflowDecisionRule(
                id="independent-assurance",
                condition="A result changes production, accepts material risk, or claims regulated, security, or release readiness.",
                decision="Use an isolated reviewer or accountable human Gate; the authoring instance cannot approve its own evidence.",
                rationale="Independent acceptance requires separate authority, context, rubric, and recorded decision evidence.",
            ),
            WorkflowDecisionRule(
                id="external-framework-adoption",
                condition="A named external framework provides a capability not already active in the selected composition.",
                decision="Keep it as an extension candidate until version, license, threat model, dependency lock, evaluation, operations, rollout, and rollback are approved.",
                rationale="A recommendation is not installation evidence or execution authority.",
            ),
        )
        stage_plan = tuple(
            WorkflowStagePlan(
                sequence=index,
                stage=f"Step {index}: {component.id}",
                component_ids=(component.id,),
                work=component.purpose,
                handoff=(
                    "Freeze structured state, Artifact identities, evidence references, and the next component contract before handoff."
                    if index < len(nesting_order)
                    else "Return the final structured outcome, limitations, and remaining owner decisions."
                ),
                gate=(
                    "Validate component schema, authority, budget, evidence, stop conditions, and project boundary."
                    if component.id in component_ids
                    else "Stop because the component is not part of the frozen composition."
                ),
            )
            for index, component in enumerate(
                sorted(
                    composition.components,
                    key=lambda item: (item.nesting_level, item.id),
                ),
                start=1,
            )
        )
        rejected_alternatives = (
            "A single unrestricted ReAct loop for the whole goal is rejected because permissions, state, evidence, and termination would be model-controlled.",
            "Role-per-Agent expansion without a context, permission, safety, parallelism, or independent-acceptance boundary is rejected.",
            "Hidden stateful hooks are rejected as substitutes for visible Graph, Workflow, approval, or rollback state.",
            "Any extension candidate is rejected as an active dependency until its adoption prerequisites pass.",
        )
        adoption_prerequisites = (
            "Confirm the capability gap and document why active Runtime components cannot meet it.",
            "Pin a maintained version and verify its license, notices, provenance, integrity, and transitive dependencies.",
            "Complete threat modeling, project isolation, least-privilege tool design, data handling, and failure-mode review.",
            "Define deterministic contracts, fixed evaluation sets, holdout and security tests, observability, budgets, and stop conditions.",
            "Release through shadow or sandbox validation, explicit approval, canary monitoring, and tested rollback.",
        )
        return WorkflowRecommendation(
            composition=composition,
            selection_mode=selection_mode,
            intent_type=intent.intent_type,
            intent_confidence=intent.confidence,
            intent_signals=intent.signals,
            selection_reasons=reasons,
            nesting_order=nesting_order,
            decision_rules=decision_rules,
            stage_plan=stage_plan,
            rejected_alternatives=rejected_alternatives,
            adoption_prerequisites=adoption_prerequisites,
            catalog_sha256=self._catalog.source_sha256,
        )

    @staticmethod
    def _load_catalog(path: Path) -> WorkflowCompositionCatalog:
        if not path.is_file() or path.is_symlink():
            raise PolicyViolationError("workflow composition catalog is missing or unsafe")
        raw_bytes = path.read_bytes()
        try:
            raw = yaml.safe_load(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, yaml.YAMLError) as error:
            raise PolicyViolationError(
                f"workflow composition catalog is unreadable: {error}"
            ) from error
        if not isinstance(raw, dict):
            raise PolicyViolationError("workflow composition catalog must be an object")
        source_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        try:
            catalog = WorkflowCompositionCatalog.model_validate(
                {**raw, "source_sha256": source_sha256}
            )
        except ValueError as error:
            raise PolicyViolationError(
                f"workflow composition catalog is invalid: {error}"
            ) from error
        identifiers = [item.id for item in catalog.compositions]
        if len(identifiers) != len(set(identifiers)):
            raise PolicyViolationError("workflow composition catalog contains duplicate IDs")
        return catalog
