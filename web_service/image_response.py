import base64
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class ImageResponse:
    media_type: str
    content: bytes

    def to_json(self) -> bytes:
        return json.dumps({
            "media_type": self.media_type,
            "content_base64": base64.b64encode(self.content).decode("ascii"),
        }).encode("utf-8")
