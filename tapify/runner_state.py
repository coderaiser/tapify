from dataclasses import dataclass, field

lazy from tapify.formatter.protocol import EventSink


@dataclass(slots=True)
class Counts:
    """Count the test cases of one run."""

    count: int = 0
    failed: int = 0
    passed: int = 0

    def inc_count(self) -> None:
        self.count += 1

    def inc_failed(self) -> None:
        self.failed += 1

    def inc_passed(self) -> None:
        self.passed += 1


@dataclass(slots=True)
class RunnerState:
    """Hold the state that the operators of one test case share."""

    formatter: EventSink
    counts: Counts = field(default_factory=Counts)
    assertions_count: int = 0
    is_ended: bool = False
    closed: bool = False
    pending: list = field(default_factory=list)
