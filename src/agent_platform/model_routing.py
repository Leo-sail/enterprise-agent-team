from __future__ import annotations

from dataclasses import dataclass

from .domain import (
    IntentClassification,
    IntentType,
    ModelCapability,
    ModelProfile,
    ModelRouteRule,
    ModelRoutingEvent,
    ModelRoutingPolicy,
    ModelRoutingUpdate,
    RoutingDecision,
    utc_now,
)
from .errors import NotFoundError, PolicyViolationError
from .store import InMemoryStore


DEFAULT_MODEL_PROFILES = (
    ModelProfile(
        id="model-a-reasoning",
        display_name="模型 A · 对话与架构推理",
        version="1.0.0",
        capabilities=(
            ModelCapability.CONVERSATION,
            ModelCapability.REASONING,
            ModelCapability.ARCHITECTURE,
            ModelCapability.DOCUMENTATION,
        ),
        description="用于对话、需求澄清、架构设计、复杂项目规划和文档生成的已批准逻辑模型。",
    ),
    ModelProfile(
        id="model-b-coding",
        display_name="模型 B · 代码实现",
        version="1.0.0",
        capabilities=(ModelCapability.CODING, ModelCapability.TESTING),
        description="用于代码生成、代码修改、测试实现和受控工程执行的已批准逻辑模型。",
    ),
    ModelProfile(
        id="model-c-review",
        display_name="模型 C · 独立审查",
        version="1.0.0",
        capabilities=(ModelCapability.REVIEW, ModelCapability.SECURITY, ModelCapability.TESTING),
        description="用于代码审查、安全审查、质量挑战和独立验证的已批准逻辑模型。",
    ),
)


DEFAULT_MODEL_ROUTES = (
    ModelRouteRule(intent_type=IntentType.CONVERSATION, model_id="model-a-reasoning"),
    ModelRouteRule(intent_type=IntentType.ARCHITECTURE, model_id="model-a-reasoning"),
    ModelRouteRule(intent_type=IntentType.COMPLEX_PROJECT, model_id="model-a-reasoning"),
    ModelRouteRule(intent_type=IntentType.CODE_GENERATION, model_id="model-b-coding"),
    ModelRouteRule(intent_type=IntentType.CODE_REVIEW, model_id="model-c-review"),
    ModelRouteRule(intent_type=IntentType.TESTING, model_id="model-c-review"),
    ModelRouteRule(intent_type=IntentType.SECURITY_REVIEW, model_id="model-c-review"),
    ModelRouteRule(intent_type=IntentType.DOCUMENTATION, model_id="model-a-reasoning"),
    ModelRouteRule(intent_type=IntentType.DATA_ANALYSIS, model_id="model-a-reasoning"),
    ModelRouteRule(intent_type=IntentType.UNKNOWN, model_id="model-a-reasoning"),
)


@dataclass(frozen=True)
class IntentScore:
    intent_type: IntentType
    signals: tuple[str, ...]
    score: int


class IntentClassifier:
    version = "intent-rule-classifier-v1"

    _signals: dict[IntentType, tuple[tuple[str, str], ...]] = {
        IntentType.SECURITY_REVIEW: (
            ("security", "security keyword"),
            ("安全", "安全关键词"),
            ("漏洞", "漏洞关键词"),
            ("渗透", "渗透测试关键词"),
            ("penetration", "penetration keyword"),
            ("vulnerability", "vulnerability keyword"),
        ),
        IntentType.CODE_REVIEW: (
            ("code review", "code review keyword"),
            ("review code", "review code keyword"),
            ("代码审查", "代码审查关键词"),
            ("代码评审", "代码评审关键词"),
            ("pull request", "pull request keyword"),
            ("pr review", "pr review keyword"),
        ),
        IntentType.CODE_GENERATION: (
            ("write code", "write code keyword"),
            ("implement", "implement keyword"),
            ("coding", "coding keyword"),
            ("编写代码", "编写代码关键词"),
            ("写代码", "写代码关键词"),
            ("开发", "开发关键词"),
            ("实现", "实现关键词"),
            ("修复代码", "修复代码关键词"),
        ),
        IntentType.ARCHITECTURE: (
            ("architecture", "architecture keyword"),
            ("system design", "system design keyword"),
            ("架构", "架构关键词"),
            ("技术方案", "技术方案关键词"),
            ("技术选型", "技术选型关键词"),
            ("系统设计", "系统设计关键词"),
        ),
        IntentType.TESTING: (
            ("test", "test keyword"),
            ("testing", "testing keyword"),
            ("unit test", "unit test keyword"),
            ("测试", "测试关键词"),
            ("回归", "回归测试关键词"),
            ("自动化测试", "自动化测试关键词"),
        ),
        IntentType.CONVERSATION: (
            ("conversation", "conversation keyword"),
            ("chat", "chat keyword"),
            ("对话", "对话关键词"),
            ("聊天", "聊天关键词"),
            ("咨询", "咨询关键词"),
            ("解释", "解释关键词"),
        ),
        IntentType.DOCUMENTATION: (
            ("documentation", "documentation keyword"),
            ("readme", "readme keyword"),
            ("文档", "文档关键词"),
            ("说明书", "说明书关键词"),
            ("接口文档", "接口文档关键词"),
        ),
        IntentType.DATA_ANALYSIS: (
            ("data analysis", "data analysis keyword"),
            ("analytics", "analytics keyword"),
            ("数据分析", "数据分析关键词"),
            ("报表", "报表关键词"),
            ("指标", "指标关键词"),
        ),
        IntentType.COMPLEX_PROJECT: (
            ("enterprise", "enterprise keyword"),
            ("large-scale", "large-scale keyword"),
            ("complex project", "complex project keyword"),
            ("企业级", "企业级关键词"),
            ("大型系统", "大型系统关键词"),
            ("复杂项目", "复杂项目关键词"),
            ("完整应用", "完整应用关键词"),
            ("多智能体", "多智能体关键词"),
        ),
    }

    def classify(self, objective: str) -> IntentClassification:
        normalized = objective.casefold()
        scored: list[IntentScore] = []
        for intent_type, candidates in self._signals.items():
            matches = tuple(label for keyword, label in candidates if keyword in normalized)
            score = len(matches)
            if intent_type == IntentType.CODE_GENERATION and (
                "write code" in normalized
                or "写代码" in normalized
                or "编写代码" in normalized
                or "实现" in normalized
            ):
                score += 2
            if intent_type == IntentType.SECURITY_REVIEW and any(
                keyword in normalized
                for keyword in ("security", "安全", "漏洞", "渗透", "penetration", "vulnerability")
            ):
                score += 2
            scored.append(IntentScore(intent_type, matches, score))
        scored.sort(key=lambda item: (item.score, item.intent_type.value), reverse=True)
        best = scored[0]
        if best.score == 0:
            return IntentClassification(
                intent_type=IntentType.UNKNOWN,
                confidence=0,
                signals=("no-high-confidence-intent-signal",),
                classifier_version=self.version,
            )
        tied = tuple(item for item in scored if item.score == best.score)
        if len(tied) > 1:
            return IntentClassification(
                intent_type=IntentType.UNKNOWN,
                confidence=0.45,
                signals=tuple(signal for item in tied for signal in item.signals),
                ambiguous_with=tuple(item.intent_type for item in tied),
                classifier_version=self.version,
            )
        confidence = min(0.99, 0.55 + (0.12 * best.score))
        return IntentClassification(
            intent_type=best.intent_type,
            confidence=confidence,
            signals=best.signals,
            classifier_version=self.version,
        )


class ModelRoutingService:
    def __init__(self, store: InMemoryStore, classifier: IntentClassifier | None = None) -> None:
        self._store = store
        self._classifier = classifier or IntentClassifier()

    def bootstrap(self) -> None:
        for profile in DEFAULT_MODEL_PROFILES:
            self._store.register_model_profile(profile)

    def models(self) -> tuple[ModelProfile, ...]:
        return self._store.list_model_profiles()

    def policy(self, tenant_id: str) -> ModelRoutingPolicy:
        stored = self._store.get_routing_policy(tenant_id)
        if stored is not None:
            return stored
        return ModelRoutingPolicy(
            tenant_id=tenant_id,
            default_model_id="model-a-reasoning",
            rules=DEFAULT_MODEL_ROUTES,
            updated_by="system-bootstrap",
        )

    def events(self, tenant_id: str) -> tuple[ModelRoutingEvent, ...]:
        return self._store.list_routing_events(tenant_id)

    def update_policy(
        self,
        tenant_id: str,
        update: ModelRoutingUpdate,
        actor_id: str,
    ) -> ModelRoutingPolicy:
        current = self.policy(tenant_id)
        self._assert_active_model(update.default_model_id)
        for rule in update.rules:
            self._assert_active_model(rule.model_id)
            if rule.fallback_model_id:
                self._assert_active_model(rule.fallback_model_id)
        policy = ModelRoutingPolicy(
            tenant_id=tenant_id,
            version=current.version + 1,
            default_model_id=update.default_model_id,
            rules=update.rules,
            classifier_version=self._classifier.version,
            updated_by=actor_id,
            updated_at=utc_now(),
        )
        saved = self._store.save_routing_policy(policy)
        self._store.append_routing_event(
            tenant_id,
            event_type="routing.policy_updated",
            actor_id=actor_id,
            payload={
                "version": saved.version,
                "default_model_id": saved.default_model_id,
                "rules": saved.rules,
            },
        )
        return saved

    def route(self, tenant_id: str, objective: str) -> RoutingDecision:
        intent = self._classifier.classify(objective)
        return self._select(tenant_id, intent)

    def route_intent(self, tenant_id: str, intent_type: IntentType) -> RoutingDecision:
        return self._select(
            tenant_id,
            IntentClassification(
                intent_type=intent_type,
                confidence=1,
                signals=("graph-node-contract",),
                classifier_version="graph-node-contract-v1",
            ),
        )

    def _select(
        self, tenant_id: str, intent: IntentClassification
    ) -> RoutingDecision:
        policy = self.policy(tenant_id)
        rule = next(
            (candidate for candidate in policy.rules if candidate.active and candidate.intent_type == intent.intent_type),
            None,
        )
        selected_model_id = policy.default_model_id
        selection_mode = "default"
        reason = "No active intent route met the deterministic confidence threshold; default model selected."
        if rule and intent.confidence >= rule.min_confidence and self._is_active(rule.model_id):
            selected_model_id = rule.model_id
            selection_mode = "primary"
            reason = f"Intent {intent.intent_type} met route confidence {intent.confidence:.2f}."
        elif rule and rule.fallback_model_id and self._is_active(rule.fallback_model_id):
            selected_model_id = rule.fallback_model_id
            selection_mode = "fallback"
            reason = f"Intent {intent.intent_type} did not meet primary route confidence; fallback selected."
        self._assert_active_model(selected_model_id)
        return RoutingDecision(
            tenant_id=tenant_id,
            intent=intent,
            selected_model_id=selected_model_id,
            selection_mode=selection_mode,
            policy_version=policy.version,
            rule_intent=rule.intent_type if rule else intent.intent_type,
            reason=reason,
        )

    def _is_active(self, model_id: str) -> bool:
        try:
            return self._store.get_model_profile(model_id).active
        except NotFoundError:
            return False

    def _assert_active_model(self, model_id: str) -> None:
        if not self._is_active(model_id):
            raise PolicyViolationError(f"routing references an inactive or unknown model: {model_id}")
