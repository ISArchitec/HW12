import json
from dataclasses import dataclass


@dataclass(frozen=True)
class ModerateReviewRequest:
    review_id: int
    action: str
    reason: str

    @classmethod
    def from_json(cls, body: bytes) -> "ModerateReviewRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"review_id", "action", "reason"}:
            raise ValueError("Expected a review ID, an action and a reason")
        review_id = data["review_id"]
        action = data["action"]
        reason = data["reason"]
        if type(review_id) is not int or not 0 < review_id < 2**63:
            raise ValueError("Invalid review ID")
        if action not in ("accept", "decline"):
            raise ValueError("Unknown moderation action")
        if not isinstance(reason, str):
            raise ValueError("Invalid reason")
        return cls(review_id, action, reason.strip())
