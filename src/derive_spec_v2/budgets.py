"""Budgets — the guards that keep an autonomous run bounded.

A budget never changes spawn ORDER (that must stay a pure function of inputs for
resume); it only decides WHETHER the next unit of work runs. Exhausted budgets
degrade to recorded coverage gaps (``W_BUDGET_TRUNCATED``), never mid-run aborts.
Thread-safe: fan-outs tick from worker threads.

``halt`` is the one exception: when a runner cannot reach its model at all
(rate limit, outage, credits), every further spawn would fail the same way, so
the halt flag stops them before they start and the run ends resumable.
"""

from __future__ import annotations

import threading

from derive_spec_v2.config import BudgetsConfig


class Budgets:
    """Call-count and cost guards over one pipeline run."""

    def __init__(self, config: BudgetsConfig) -> None:
        self._max_calls = config.max_calls
        self._max_cost_usd = config.max_cost_usd
        self._lock = threading.Lock()
        self._halted: str | None = None
        self._halt_cause: object | None = None
        self.calls = 0
        self.cost_usd = 0.0
        # calls replayed from the journal: part of the run's totals, never of a
        # budget (budgets limit new spending); counted once per key
        self.replayed_calls = 0
        self.replayed_cost_usd = 0.0
        self._replayed: set[str] = set()
        self.replayed_by_template: dict[str, int] = {}  # per call template, for the report (D9)

    @property
    def remaining_calls(self) -> int:
        with self._lock:
            return max(0, self._max_calls - self.calls)

    def can_spawn(self, calls: int = 1) -> bool:
        """True when ``calls`` more calls fit inside every enforced budget."""
        with self._lock:
            if self._halted:
                return False
            if self.calls + calls > self._max_calls:
                return False
            if self._max_cost_usd is not None and self.cost_usd >= self._max_cost_usd:
                return False
            return True

    def tick(self, calls: int = 1, cost_usd: float | None = None) -> None:
        with self._lock:
            self.calls += calls
            if cost_usd is not None:
                self.cost_usd += cost_usd

    def count_replay(self, key: str, calls: int, cost_usd: float, template: str = "") -> None:
        """A call an earlier invocation journaled, replayed by this one."""
        with self._lock:
            if key in self._replayed:
                return
            self._replayed.add(key)
            self.replayed_calls += calls
            self.replayed_cost_usd += cost_usd
            if template:
                self.replayed_by_template[template] = self.replayed_by_template.get(template, 0) + 1

    @property
    def run_calls(self) -> int:
        """Every call of the run so far: this invocation's spawns plus replays."""
        with self._lock:
            return self.calls + self.replayed_calls

    @property
    def run_cost_usd(self) -> float:
        with self._lock:
            return self.cost_usd + self.replayed_cost_usd

    def halt(self, reason: str, *, cause: object | None = None) -> None:
        """Stop every further spawn: the runner cannot reach its model.

        ``cause`` (the stopping error) lets a halted sibling report the SAME stop —
        the call that failed and its finding code — instead of its own label."""
        with self._lock:
            self._halted = reason
            self._halt_cause = cause

    @property
    def halt_cause(self) -> object | None:
        with self._lock:
            return self._halt_cause

    @property
    def halted(self) -> str | None:
        """The halt reason, or None while the runner is healthy."""
        with self._lock:
            return self._halted

    @property
    def exhausted(self) -> bool:
        if self.calls >= self._max_calls:
            return True
        return self._max_cost_usd is not None and self.cost_usd >= self._max_cost_usd

    def summary(self) -> dict[str, float | int | None]:
        return {
            "calls": self.calls,
            "max_calls": self._max_calls,
            "cost_usd": round(self.cost_usd, 4),
            "max_cost_usd": self._max_cost_usd,
        }
