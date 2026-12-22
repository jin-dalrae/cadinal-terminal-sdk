from __future__ import annotations

from typing import Any


class CadinalError(Exception):
    """Base exception for all cadinal-terminal SDK errors."""


class CadinalAPIError(CadinalError):
    """Raised when the Cadinal Terminal API returns an error response."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        next_actions: list[dict[str, Any]] | None = None,
        response_body: Any = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.next_actions = next_actions or []
        self.response_body = response_body
        super().__init__(f"[{status_code}] {code}: {message}")
