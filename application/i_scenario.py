from typing import Protocol


class IScenario(Protocol):
    def run(self) -> str | None: ...
