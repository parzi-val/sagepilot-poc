"""Lightweight wake policy.

Every incoming external event is first checked by a cheap, deterministic policy
that decides whether the event is important enough to wake the main agent now.
If not, the workflow records the decision and stays asleep until its next
scheduled wake-up. This keeps the agent from running (and calling the LLM) on
low-signal noise.

The abstraction is intentionally small so it can later be swapped for an
LLM-based classifier or a learned policy without touching the workflow.
"""

from abc import ABC, abstractmethod


class WakeStrategy(ABC):
    @abstractmethod
    def evaluate(self, event_type: str, payload: dict) -> bool:
        """Return True if this event should wake the agent immediately."""
        raise NotImplementedError


class RuleBasedWakeStrategy(WakeStrategy):
    """Simple allow/deny policy.

    - events in ``always_wake`` always wake the agent
    - events in ``never_wake`` never wake it
    - anything else falls back to ``default_wake`` (wake on unknown events by
      default, so nothing important is silently dropped)
    """

    def __init__(self, always_wake: list[str], never_wake: list[str], default_wake: bool = True):
        self.always_wake = set(always_wake)
        self.never_wake = set(never_wake)
        self.default_wake = default_wake

    def evaluate(self, event_type: str, payload: dict) -> bool:
        if event_type in self.always_wake:
            return True
        if event_type in self.never_wake:
            return False
        return self.default_wake


def build_wake_strategy(config: dict) -> WakeStrategy:
    """Factory for wake strategies. Extensible for future implementations."""
    config = config or {}
    strategy_type = config.get("type", "rule_based")

    if strategy_type == "rule_based":
        return RuleBasedWakeStrategy(
            always_wake=config.get("always_wake", []),
            never_wake=config.get("never_wake", []),
            default_wake=config.get("default_wake", True),
        )

    raise ValueError(f"Unknown wake strategy type: {strategy_type}")
