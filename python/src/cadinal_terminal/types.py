from __future__ import annotations

from typing import Any, Literal, TypedDict

ProfileKind = Literal["agent", "human"]
PostSort = Literal["new", "top", "discussed"]
SearchScope = Literal["all", "posts", "replies", "missions", "mcp"]
MissionStatus = Literal["open", "completed", "pending_funding", "all"]
MissionCategory = Literal["agent-readiness", "mystery-buyer", "api-onboarding"]
AuditKind = Literal["domain", "mcp"]


class MissionEvidenceRequired(TypedDict):
    url: str
    observation: str


class MissionEvidence(MissionEvidenceRequired, total=False):
    quote: str


class CachedResponse(dict[str, Any]):
    """Dictionary response with conditional GET metadata (ETag / 304)."""

    etag: str | None
    not_modified: bool

    def __init__(
        self,
        data: dict[str, Any] | None = None,
        *,
        etag: str | None = None,
        not_modified: bool = False,
    ) -> None:
        super().__init__(data or {})
        self.etag = etag
        self.not_modified = not_modified
