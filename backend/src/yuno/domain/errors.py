"""Domain-level errors. Raised by entities and use cases; mapped to transport
errors at the adapter edge (never let framework exceptions leak inward)."""

from __future__ import annotations


class DomainError(Exception):
    """Base for all domain/application errors."""


class ValidationError(DomainError):
    """An entity invariant was violated."""


class NotFoundError(DomainError):
    """A requested aggregate does not exist."""


class GuardrailViolation(DomainError):
    """An agent attempted an action its guardrails forbid."""


class BlockedActionError(GuardrailViolation):
    """An agent attempted a tool call on its blocked-actions list."""


class CostCapExceeded(GuardrailViolation):
    """A run pushed an agent past its configured cost cap."""


class ApprovalRequired(DomainError):
    """A privileged capability needs human sign-off before it can run."""


class WorkflowError(DomainError):
    """The workflow graph could not be executed as specified."""


class AmbiguousRouteError(WorkflowError):
    """A node has multiple out-edges and the runtime gave no way to choose."""


class LoopLimitExceeded(WorkflowError):
    """A feedback loop did not converge within the configured step budget."""
