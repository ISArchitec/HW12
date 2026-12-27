import json
from dataclasses import dataclass


@dataclass(frozen=True)
class SupportRequestsResponse:
    support_requests: tuple[dict[str, int | str | None], ...]

    def to_json(self) -> bytes:
        return json.dumps({"support_requests": self.support_requests}, ensure_ascii=False).encode("utf-8")
