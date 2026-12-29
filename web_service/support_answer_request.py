import json
from dataclasses import dataclass


@dataclass(frozen=True)
class SupportAnswerRequest:
    answer: str

    @classmethod
    def from_json(cls, body: bytes) -> "SupportAnswerRequest":
        try:
            data = json.loads(body.decode("utf-8"))
        except RecursionError as error:
            raise ValueError("JSON nesting too deep") from error
        if type(data) is not dict or set(data) != {"answer"}:
            raise ValueError("Expected an answer")
        answer = data["answer"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Invalid answer")
        return cls(answer.strip())
