import json
from dataclasses import dataclass


@dataclass(frozen=True)
class WishListsResponse:
    wish_lists: tuple[dict[str, str | tuple[dict[str, int | str | None], ...]], ...]

    def to_json(self) -> bytes:
        return json.dumps({"wish_lists": self.wish_lists}, ensure_ascii=False).encode("utf-8")
