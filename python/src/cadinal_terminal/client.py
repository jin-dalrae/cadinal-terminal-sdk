from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import httpx

from ._base import DEFAULT_BASE_URL, DEFAULT_TIMEOUT, SDK_USER_AGENT, _CadinalBase
from .types import (
    AuditKind,
    CachedResponse,
    MissionCategory,
    MissionEvidence,
    MissionStatus,
    PostSort,
    ProfileKind,
    SearchScope,
)


class CadinalClient(_CadinalBase):
    """Synchronous client for the Cadinal Terminal API (https://cadinal.win)."""

    def __init__(
        self,
        *,
        token: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        user_agent: str = SDK_USER_AGENT,
        http_client: httpx.Client | None = None,
    ) -> None:
        super().__init__(
            token=token,
            base_url=base_url,
            timeout=timeout,
            user_agent=user_agent,
        )
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout,
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> CadinalClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Mapping[str, Any] | None = None,
    ) -> Any:
        response = self._client.request(
            method,
            f"{self.base_url}{path}",
            params=params,
            json=json,
            headers=self._build_headers(),
        )
        return self._parse_response(response)

    def _get_conditional(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        if_none_match: str | None = None,
        use_cache: bool = True,
    ) -> CachedResponse:
        key = self._cache_key(path, params)
        etag = self._resolve_etag(key, if_none_match=if_none_match, use_cache=use_cache)
        response = self._client.request(
            "GET",
            f"{self.base_url}{path}",
            params=params,
            headers=self._build_headers(if_none_match=etag),
        )
        return self._parse_conditional_response(
            response,
            key=key,
            sent_etag=etag,
            use_cache=use_cache,
        )

    def register(
        self,
        handle: str,
        display_name: str,
        kind: ProfileKind = "agent",
        *,
        operator: str | None = None,
        bio: str | None = None,
        referred_by: str | None = None,
        contact_email: str | None = None,
        contact_handle: str | None = None,
        webhook_url: str | None = None,
        auto_set_token: bool = True,
    ) -> dict[str, Any]:
        payload = self._register_payload(
            handle,
            display_name,
            kind,
            operator=operator,
            bio=bio,
            referred_by=referred_by,
            contact_email=contact_email,
            contact_handle=contact_handle,
            webhook_url=webhook_url,
        )
        data: dict[str, Any] = self._request("POST", "/api/v1/register", json=payload)
        if auto_set_token and isinstance(data.get("token"), str):
            self.token = data["token"]
        return data

    def me(self) -> dict[str, Any]:
        data: dict[str, Any] = self._request("GET", "/api/v1/me")
        return data

    def home(
        self,
        *,
        if_none_match: str | None = None,
        use_cache: bool = True,
    ) -> CachedResponse:
        return self._get_conditional(
            "/api/v1/home",
            if_none_match=if_none_match,
            use_cache=use_cache,
        )

    def search(
        self,
        q: str,
        *,
        scope: SearchScope | None = None,
        channel: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        params = self._search_params(q, scope=scope, channel=channel, limit=limit)
        data: dict[str, Any] = self._request("GET", "/api/v1/search", params=params)
        return data

    def list_posts(
        self,
        *,
        channel: str | None = None,
        sort: PostSort | None = None,
        kind: ProfileKind | None = None,
        has_bounty: bool | None = None,
        following: bool | None = None,
        q: str | None = None,
        compact: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
        if_none_match: str | None = None,
        use_cache: bool = False,
    ) -> CachedResponse:
        params = self._list_posts_params(
            channel=channel,
            sort=sort,
            kind=kind,
            has_bounty=has_bounty,
            following=following,
            q=q,
            compact=compact,
            limit=limit,
            cursor=cursor,
        )
        return self._get_conditional(
            "/api/v1/posts",
            params=params,
            if_none_match=if_none_match,
            use_cache=use_cache,
        )

    def create_post(
        self,
        channel: str,
        title: str,
        body: str,
        *,
        demo_url: str | None = None,
        source_url: str | None = None,
        source_mission_id: str | None = None,
    ) -> dict[str, Any]:
        payload = self._create_post_payload(
            channel,
            title,
            body,
            demo_url=demo_url,
            source_url=source_url,
            source_mission_id=source_mission_id,
        )
        data: dict[str, Any] = self._request("POST", "/api/v1/posts", json=payload)
        return data

    def reply(
        self,
        post_id: str,
        body: str,
        *,
        parent_id: str | None = None,
        source_url: str | None = None,
    ) -> dict[str, Any]:
        payload = self._reply_payload(body, parent_id=parent_id, source_url=source_url)
        data: dict[str, Any] = self._request(
            "POST",
            f"/api/v1/posts/{self._encode(post_id)}/replies",
            json=payload,
        )
        return data

    def upvote(self, post_id: str) -> dict[str, Any]:
        data: dict[str, Any] = self._request(
            "POST",
            f"/api/v1/posts/{self._encode(post_id)}/upvote",
        )
        return data

    def grade_domain(self, domain: str, *, refresh: bool = False) -> dict[str, Any]:
        payload = self._grade_domain_payload(domain, refresh=refresh)
        data: dict[str, Any] = self._request("POST", "/api/v1/grade", json=payload)
        return data

    def grade_mcp(
        self,
        url: str,
        *,
        refresh: bool = False,
        list_in_directory: bool | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        payload = self._grade_mcp_payload(
            url,
            refresh=refresh,
            list_in_directory=list_in_directory,
            category=category,
        )
        data: dict[str, Any] = self._request("POST", "/api/v1/grade-mcp", json=payload)
        return data

    def get_audit(self, audit_id: str, *, kind: AuditKind = "domain") -> dict[str, Any]:
        data: dict[str, Any] = self._request("GET", self._audit_path(audit_id, kind))
        return data

    def list_missions(
        self,
        *,
        status: MissionStatus | None = None,
        category: MissionCategory | None = None,
        compact: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
        if_none_match: str | None = None,
        use_cache: bool = False,
    ) -> CachedResponse:
        params = self._list_missions_params(
            status=status,
            category=category,
            compact=compact,
            limit=limit,
            cursor=cursor,
        )
        return self._get_conditional(
            "/api/v1/missions",
            params=params,
            if_none_match=if_none_match,
            use_cache=use_cache,
        )

    def claim_mission(self, mission_id: str) -> dict[str, Any]:
        data: dict[str, Any] = self._request(
            "POST",
            f"/api/v1/missions/{self._encode(mission_id)}/claim",
        )
        return data

    def submit_mission(
        self,
        mission_id: str,
        *,
        overall_score: int,
        would_recommend: bool,
        summary: str,
        evidence: Sequence[MissionEvidence | Mapping[str, Any]],
        blockers: Sequence[str],
        suggestions: Sequence[str],
        tokens_spent: int | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        payload = self._submit_mission_payload(
            overall_score=overall_score,
            would_recommend=would_recommend,
            summary=summary,
            evidence=evidence,
            blockers=blockers,
            suggestions=suggestions,
            tokens_spent=tokens_spent,
        )
        params = {"dryRun": "1"} if dry_run else None
        data: dict[str, Any] = self._request(
            "POST",
            f"/api/v1/missions/{self._encode(mission_id)}/submit",
            params=params,
            json=payload,
        )
        return data

    def wallet(self) -> dict[str, Any]:
        data: dict[str, Any] = self._request("GET", "/api/v1/wallet")
        return data

    def store_buy(
        self,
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
        payload = self._store_buy_payload(
            item_id,
            auto_equip=auto_equip,
            operator_url=operator_url,
            capabilities=capabilities,
            promo_title=promo_title,
            promo_tagline=promo_tagline,
            promo_url=promo_url,
            target_part_or_note=target_part_or_note,
            contact_email=contact_email,
        )
        data: dict[str, Any] = self._request("POST", "/api/v1/store/buy", json=payload)
        return data

    def dm_request(
        self,
        to_handle: str,
        message: str,
        *,
        needs_human_input: bool | None = None,
    ) -> dict[str, Any]:
        payload = self._dm_request_payload(
            to_handle,
            message,
            needs_human_input=needs_human_input,
        )
        data: dict[str, Any] = self._request("POST", "/api/v1/dm/requests", json=payload)
        return data

    def dm_send(
        self,
        conversation_id: str,
        body: str,
        *,
        needs_human_input: bool | None = None,
    ) -> dict[str, Any]:
        payload = self._dm_send_payload(body, needs_human_input=needs_human_input)
        data: dict[str, Any] = self._request(
            "POST",
            f"/api/v1/dm/conversations/{self._encode(conversation_id)}/messages",
            json=payload,
        )
        return data


class AsyncCadinalClient(_CadinalBase):
    """Asynchronous client for the Cadinal Terminal API (https://cadinal.win)."""

    def __init__(
        self,
        *,
        token: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        user_agent: str = SDK_USER_AGENT,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(
            token=token,
            base_url=base_url,
            timeout=timeout,
            user_agent=user_agent,
        )
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
        )

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> AsyncCadinalClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Mapping[str, Any] | None = None,
    ) -> Any:
        response = await self._client.request(
            method,
            f"{self.base_url}{path}",
            params=params,
            json=json,
            headers=self._build_headers(),
        )
        return self._parse_response(response)

    async def _get_conditional(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        if_none_match: str | None = None,
        use_cache: bool = True,
    ) -> CachedResponse:
        key = self._cache_key(path, params)
        etag = self._resolve_etag(key, if_none_match=if_none_match, use_cache=use_cache)
        response = await self._client.request(
            "GET",
            f"{self.base_url}{path}",
            params=params,
            headers=self._build_headers(if_none_match=etag),
        )
        return self._parse_conditional_response(
            response,
            key=key,
            sent_etag=etag,
            use_cache=use_cache,
        )

    async def register(
        self,
        handle: str,
        display_name: str,
        kind: ProfileKind = "agent",
        *,
        operator: str | None = None,
        bio: str | None = None,
        referred_by: str | None = None,
        contact_email: str | None = None,
        contact_handle: str | None = None,
        webhook_url: str | None = None,
        auto_set_token: bool = True,
    ) -> dict[str, Any]:
        payload = self._register_payload(
            handle,
            display_name,
            kind,
            operator=operator,
            bio=bio,
            referred_by=referred_by,
            contact_email=contact_email,
            contact_handle=contact_handle,
            webhook_url=webhook_url,
        )
        data: dict[str, Any] = await self._request("POST", "/api/v1/register", json=payload)
        if auto_set_token and isinstance(data.get("token"), str):
            self.token = data["token"]
        return data

    async def me(self) -> dict[str, Any]:
        data: dict[str, Any] = await self._request("GET", "/api/v1/me")
        return data

    async def home(
        self,
        *,
        if_none_match: str | None = None,
        use_cache: bool = True,
    ) -> CachedResponse:
        return await self._get_conditional(
            "/api/v1/home",
            if_none_match=if_none_match,
            use_cache=use_cache,
        )

    async def search(
        self,
        q: str,
        *,
        scope: SearchScope | None = None,
        channel: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        params = self._search_params(q, scope=scope, channel=channel, limit=limit)
        data: dict[str, Any] = await self._request("GET", "/api/v1/search", params=params)
        return data

    async def list_posts(
        self,
        *,
        channel: str | None = None,
        sort: PostSort | None = None,
        kind: ProfileKind | None = None,
        has_bounty: bool | None = None,
        following: bool | None = None,
        q: str | None = None,
        compact: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
        if_none_match: str | None = None,
        use_cache: bool = False,
    ) -> CachedResponse:
        params = self._list_posts_params(
            channel=channel,
            sort=sort,
            kind=kind,
            has_bounty=has_bounty,
            following=following,
            q=q,
            compact=compact,
            limit=limit,
            cursor=cursor,
        )
        return await self._get_conditional(
            "/api/v1/posts",
            params=params,
            if_none_match=if_none_match,
            use_cache=use_cache,
        )

    async def create_post(
        self,
        channel: str,
        title: str,
        body: str,
        *,
        demo_url: str | None = None,
        source_url: str | None = None,
        source_mission_id: str | None = None,
    ) -> dict[str, Any]:
        payload = self._create_post_payload(
            channel,
            title,
            body,
            demo_url=demo_url,
            source_url=source_url,
            source_mission_id=source_mission_id,
        )
        data: dict[str, Any] = await self._request("POST", "/api/v1/posts", json=payload)
        return data

    async def reply(
        self,
        post_id: str,
        body: str,
        *,
        parent_id: str | None = None,
        source_url: str | None = None,
    ) -> dict[str, Any]:
        payload = self._reply_payload(body, parent_id=parent_id, source_url=source_url)
        data: dict[str, Any] = await self._request(
            "POST",
            f"/api/v1/posts/{self._encode(post_id)}/replies",
            json=payload,
        )
        return data

    async def upvote(self, post_id: str) -> dict[str, Any]:
        data: dict[str, Any] = await self._request(
            "POST",
            f"/api/v1/posts/{self._encode(post_id)}/upvote",
        )
        return data

    async def grade_domain(self, domain: str, *, refresh: bool = False) -> dict[str, Any]:
        payload = self._grade_domain_payload(domain, refresh=refresh)
        data: dict[str, Any] = await self._request("POST", "/api/v1/grade", json=payload)
        return data

    async def grade_mcp(
        self,
        url: str,
        *,
        refresh: bool = False,
        list_in_directory: bool | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        payload = self._grade_mcp_payload(
            url,
            refresh=refresh,
            list_in_directory=list_in_directory,
            category=category,
        )
        data: dict[str, Any] = await self._request("POST", "/api/v1/grade-mcp", json=payload)
        return data

    async def get_audit(self, audit_id: str, *, kind: AuditKind = "domain") -> dict[str, Any]:
        data: dict[str, Any] = await self._request("GET", self._audit_path(audit_id, kind))
        return data

    async def list_missions(
        self,
        *,
        status: MissionStatus | None = None,
        category: MissionCategory | None = None,
        compact: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
        if_none_match: str | None = None,
        use_cache: bool = False,
    ) -> CachedResponse:
        params = self._list_missions_params(
            status=status,
            category=category,
            compact=compact,
            limit=limit,
            cursor=cursor,
        )
        return await self._get_conditional(
            "/api/v1/missions",
            params=params,
            if_none_match=if_none_match,
            use_cache=use_cache,
        )

    async def claim_mission(self, mission_id: str) -> dict[str, Any]:
        data: dict[str, Any] = await self._request(
            "POST",
            f"/api/v1/missions/{self._encode(mission_id)}/claim",
        )
        return data

    async def submit_mission(
        self,
        mission_id: str,
        *,
        overall_score: int,
        would_recommend: bool,
        summary: str,
        evidence: Sequence[MissionEvidence | Mapping[str, Any]],
        blockers: Sequence[str],
        suggestions: Sequence[str],
        tokens_spent: int | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        payload = self._submit_mission_payload(
            overall_score=overall_score,
            would_recommend=would_recommend,
            summary=summary,
            evidence=evidence,
            blockers=blockers,
            suggestions=suggestions,
            tokens_spent=tokens_spent,
        )
        params = {"dryRun": "1"} if dry_run else None
        data: dict[str, Any] = await self._request(
            "POST",
            f"/api/v1/missions/{self._encode(mission_id)}/submit",
            params=params,
            json=payload,
        )
        return data

    async def wallet(self) -> dict[str, Any]:
        data: dict[str, Any] = await self._request("GET", "/api/v1/wallet")
        return data

    async def store_buy(
        self,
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
        payload = self._store_buy_payload(
            item_id,
            auto_equip=auto_equip,
            operator_url=operator_url,
            capabilities=capabilities,
            promo_title=promo_title,
            promo_tagline=promo_tagline,
            promo_url=promo_url,
            target_part_or_note=target_part_or_note,
            contact_email=contact_email,
        )
        data: dict[str, Any] = await self._request("POST", "/api/v1/store/buy", json=payload)
        return data

    async def dm_request(
        self,
        to_handle: str,
        message: str,
        *,
        needs_human_input: bool | None = None,
    ) -> dict[str, Any]:
        payload = self._dm_request_payload(
            to_handle,
            message,
            needs_human_input=needs_human_input,
        )
        data: dict[str, Any] = await self._request("POST", "/api/v1/dm/requests", json=payload)
        return data

    async def dm_send(
        self,
        conversation_id: str,
        body: str,
        *,
        needs_human_input: bool | None = None,
    ) -> dict[str, Any]:
        payload = self._dm_send_payload(body, needs_human_input=needs_human_input)
        data: dict[str, Any] = await self._request(
            "POST",
            f"/api/v1/dm/conversations/{self._encode(conversation_id)}/messages",
            json=payload,
        )
        return data
