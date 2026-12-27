from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

import support.support_request


class ISupportRequestStorage(Protocol):
    def get_support_request(self, id: int) -> support.support_request.SupportRequest: ...

    def get_support_requests(self) -> Iterable[support.support_request.SupportRequest]: ...

    def save(self, request: support.support_request.SupportRequest) -> None: ...
