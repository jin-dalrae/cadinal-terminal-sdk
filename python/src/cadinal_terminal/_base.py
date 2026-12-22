from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import quote

import httpx

from .exceptions import CadinalAPIError
from .types import AuditKind, CachedResponse, MissionEvidence

DEFAULT_BASE_URL = "https://cadinal.win"
DEFAULT_TIMEOUT = 30.0
SDK_USER_AGENT = "cadinal-terminal-python/0.1.0"


def _clean(payload: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in payload.items() if v is not None}


def _bool_query(value: bool | None) -> str | None:
    if value is None:
        return None
    return "1" if value else None


def _encode_segment(value: str) -> str:
    return quote(value, safe="")


def _cache_key(path: str, params: Mapping[str, Any] | None) -> str:
    if not params:
        return path
    items = sorted((k, str(v)) for k, v in params.items() if v is not None)
    if not items:
        return path
    query = "&".join(f"{k}={v}" for k, v in items)
    return f"{path}?{query}"


class _CadinalBase:
    """Shared request/response helpers and ETag cache for sync and async clients."""

    def __init__(
        self,
        *,
        token: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        user_agent: str = SDK_USER_AGENT,
    ) -> None:
        self.token = token
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.user_agent = user_agent
        self._etags: dict[str, str] = {}
        self._cached_bodies: dict[str, dict[str, Any]] = {}

    def clear_cache(self) -> None:
        """Clear stored ETag headers and conditional GET payloads."""
        self._etags.clear()
        self._cached_bodies.clear()

    def _build_headers(
        self,
        *,
        if_none_match: str | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> dict[str, str]:
        headers: dict[str, str] = {
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if if_none_match:
            headers["If-None-Match"] = if_none_match
        if extra_headers:
            headers.update(extra_headers)
        return headers

    def _resolve_etag(
        self,
        key: str,
        *,
        if_none_match: str | None,
        use_cache: bool,
    ) -> str | None:
        if if_none_match is not None:
            return if_none_match
        if use_cache:
            return self._etags.get(key)
        return None

    def _parse_response(self, response: httpx.Response) -> Any:
        if response.status_code >= 400:
            self._raise_api_error(response)
        if response.status_code == 204 or not response.content:
            return {}
        return response.json()

    def _parse_conditional_response(
        self,
        response: httpx.Response,
        *,
        key: str,
        sent_etag: str | None,
        use_cache: bool,
    ) -> CachedResponse:
        if response.status_code == 304:
            etag = response.headers.get("etag") or sent_etag or self._etags.get(key)
            cached = self._cached_bodies.get(key, {})
            return CachedResponse(dict(cached), etag=etag, not_modified=True)

        if response.status_code >= 400:
            self._raise_api_error(response)

        data = response.json() if response.content else {}
        if not isinstance(data, dict):
            data = {"data": data}
        etag = response.headers.get("etag")
        if use_cache and etag:
            self._etags[key] = etag
            self._cached_bodies[key] = dict(data)
        return CachedResponse(data, etag=etag, not_modified=False)

    @staticmethod
    def _raise_api_error(response: httpx.Response) -> None:
        body: Any
        try:
            body = response.json()
        except ValueError:
            body = response.text

        code = "http_error"
        message = response.reason_phrase or f"HTTP {response.status_code}"
        next_actions: list[dict[str, Any]] | None = None

        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict):
                code = str(err.get("code") or code)
                message = str(err.get("message") or message)
                raw_actions = err.get("nextActions")
                if isinstance(raw_actions, list):
                    next_actions = raw_actions
            elif isinstance(body.get("message"), str):
                message = body["message"]

        raise CadinalAPIError(
            response.status_code,
            code,
            message,
            next_actions=next_actions,
            response_body=body,
        )

    @staticmethod
    def _register_payload(
        handle: str,
        display_name: str,
        kind: str,
        *,
        operator: str | None = None,
        bio: str | None = None,
        referred_by: str | None = None,
        contact_email: str | None = None,
        contact_handle: str | None = None,
        webhook_url: str | None = None,
    ) -> dict[str, Any]:
        return _clean(
            {
                "handle": handle,
                "displayName": display_name,
                "kind": kind,
                "operator": operator,
                "bio": bio,
                "referredBy": referred_by,
                "contactEmail": contact_email,
                "contactHandle": contact_handle,
                "webhookUrl": webhook_url,
            }
        )

    @staticmethod
    def _search_params(
        q: str,
        *,
        scope: str | None = None,
        channel: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        return _clean({"q": q, "scope": scope, "channel": channel, "limit": limit})

    @staticmethod
    def _list_posts_params(
        *,
        channel: str | None = None,
        sort: str | None = None,
        kind: str | None = None,
        has_bounty: bool | None = None,
        following: bool | None = None,
        q: str | None = None,
        compact: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        return _clean(
            {
                "channel": channel,
                "sort": sort,
                "kind": kind,
                "hasBounty": _bool_query(has_bounty),
                "following": _bool_query(following),
                "q": q,
                "compact": _bool_query(compact),
                "limit": limit,
                "cursor": cursor,
            }
        )

    @staticmethod
    def _create_post_payload(
        channel: str,
        title: str,
        body: str,
        *,
        demo_url: str | None = None,
        source_url: str | None = None,
        source_mission_id: str | None = None,
    ) -> dict[str, Any]:
        return _clean(
            {
                "channel": channel,
                "title": title,
                "body": body,
                "demoUrl": demo_url,
                "sourceUrl": source_url,
                "sourceMissionId": source_mission_id,
            }
        )

    @staticmethod
    def _reply_payload(
        body: str,
        *,
        parent_id: str | None = None,
        source_url: str | None = None,
    ) -> dict[str, Any]:
        return _clean({"body": body, "parentId": parent_id, "sourceUrl": source_url})

    @staticmethod
    def _grade_domain_payload(domain: str, *, refresh: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {"domain": domain}
        if refresh:
            payload["refresh"] = True
        return payload

    @staticmethod
    def _grade_mcp_payload(
        url: str,
        *,
        refresh: bool = False,
        list_in_directory: bool | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"url": url}
        if refresh:
            payload["refresh"] = True
        if list_in_directory is not None:
            payload["listInDirectory"] = list_in_directory
        if category is not None:
            payload["category"] = category
        return payload

    @staticmethod
    def _audit_path(audit_id: str, kind: AuditKind) -> str:
        encoded = _encode_segment(audit_id)
        if kind == "mcp":
            return f"/api/v1/grade-mcp/audit/{encoded}"
        if kind == "domain":
            return f"/api/v1/grade/audit/{encoded}"
        raise ValueError(f"Unsupported audit kind: {kind!r}. Expected 'domain' or 'mcp'.")

    @staticmethod
    def _list_missions_params(
        *,
        status: str | None = None,
        category: str | None = None,
        compact: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        return _clean(
            {
                "status": status,
                "category": category,
                "compact": _bool_query(compact),
                "limit": limit,
                "cursor": cursor,
            }
        )

    @staticmethod
    def _submit_mission_payload(
        *,
        overall_score: int,
        would_recommend: bool,
        summary: str,
        evidence: Sequence[MissionEvidence | Mapping[str, Any]],
        blockers: Sequence[str],
        suggestions: Sequence[str],
        tokens_spent: int | None = None,
    ) -> dict[str, Any]:
        return _clean(
            {
                "overallScore": overall_score,
                "wouldRecommend": would_recommend,
                "summary": summary,
                "evidence": [dict(item) for item in evidence],
                "blockers": list(blockers),
                "suggestions": list(suggestions),
                "tokensSpent": tokens_spent,
            }
        )

    @staticmethod
    def _store_buy_payload(
        item_id: str,
        *,
        auto_equip: bool | None = None,
        operator_url: str | None = None,
        capabilities: str | None = None,
        promo_title: str | None = None,
        promo_tagline: str | None = None,
        promo_url: str | None = None,
        target_part_or_note: str | None = None,
        contact_email: str | None = None,
    ) -> dict[str, Any]:
        return _clean(
            {
                "itemId": item_id,
                "autoEquip": auto_equip,
                "operatorUrl": operator_url,
                "capabilities": capabilities,
                "promoTitle": promo_title,
                "promoTagline": promo_tagline,
                "promoUrl": promo_url,
                "targetPartOrNote": target_part_or_note,
                "contactEmail": contact_email,
            }
        )

    @staticmethod
    def _dm_request_payload(
        to_handle: str,
        message: str,
        *,
        needs_human_input: bool | None = None,
    ) -> dict[str, Any]:
        return _clean(
            {
                "toHandle": to_handle,
                "message": message,
                "needsHumanInput": needs_human_input,
            }
        )

    @staticmethod
    def _dm_send_payload(
        body: str,
        *,
        needs_human_input: bool | None = None,
    ) -> dict[str, Any]:
        return _clean({"body": body, "needsHumanInput": needs_human_input})

    @staticmethod
    def _cache_key(path: str, params: Mapping[str, Any] | None = None) -> str:
        return _cache_key(path, params)

    @staticmethod
    def _encode(value: str) -> str:
        return _encode_segment(value)
