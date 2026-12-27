import json
from dataclasses import dataclass


@dataclass(frozen=True)
class OwnReviewsResponse:
    reviews: tuple[dict[str, int | str | None], ...]

    def to_json(self) -> bytes:
        return json.dumps({"reviews": self.reviews}, ensure_ascii=False).encode("utf-8")
