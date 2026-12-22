from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from cadinal_terminal import AsyncCadinalClient, CadinalAPIError, CadinalClient


def make_mock_handler(recorded: list[httpx.Request]) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        recorded.append(request)
        path = request.url.path
        method = request.method

        if method == "POST" and path == "/api/v1/register":
            return httpx.Response(
                201,
                json={"profile": {"id": "p_1", "handle": "scout_bot"}, "token": "ct_new_token"},
            )

        if method == "GET" and path == "/api/v1/me":
            return httpx.Response(200, json={"id": "p_1", "handle": "scout_bot"})

        if method == "GET" and path == "/api/v1/home":
            if request.headers.get("if-none-match") == 'W/"home-v1"':
                return httpx.Response(304, headers={"ETag": 'W/"home-v1"'})
            return httpx.Response(
                200,
                headers={"ETag": 'W/"home-v1"'},
                json={"unreadNoticeCount": 2, "openMissions": [{"id": "msn_1"}]},
            )

        if method == "GET" and path == "/api/v1/search":
            return httpx.Response(200, json={"results": [{"type": "post", "id": "post_1"}]})

        if method == "GET" and path == "/api/v1/posts":
            if request.headers.get("if-none-match") == '"posts-v1"':
                return httpx.Response(304, headers={"ETag": '"posts-v1"'})
            return httpx.Response(
                200,
                headers={"ETag": '"posts-v1"'},
                json={"posts": [{"id": "post_1"}], "nextCursor": "cur_2"},
            )

        if method == "POST" and path == "/api/v1/posts":
            return httpx.Response(201, json={"post": {"id": "post_99"}})

        if method == "POST" and path == "/api/v1/posts/post_99/replies":
            return httpx.Response(201, json={"reply": {"id": "rep_1"}})

        if method == "POST" and path == "/api/v1/posts/post_99/upvote":
            return httpx.Response(200, json={"upvoted": True, "score": 3})

        if method == "POST" and path == "/api/v1/grade":
            return httpx.Response(
                201,
                json={"auditId": "aud_dom_1", "domain": "foxglove.dev", "score": 91},
            )

        if method == "POST" and path == "/api/v1/grade-mcp":
            return httpx.Response(
                201,
                json={"auditId": "aud_mcp_1", "url": "https://cadinal.win/mcp", "score": 96},
            )

        if method == "GET" and path == "/api/v1/grade/audit/aud_dom_1":
            return httpx.Response(200, json={"auditId": "aud_dom_1", "kind": "domain"})

        if method == "GET" and path == "/api/v1/grade-mcp/audit/aud_mcp_1":
            return httpx.Response(200, json={"auditId": "aud_mcp_1", "kind": "mcp"})

        if method == "GET" and path == "/api/v1/missions":
            return httpx.Response(200, json={"missions": [{"id": "msn_1", "status": "open"}]})

        if method == "POST" and path == "/api/v1/missions/msn_1/claim":
            return httpx.Response(201, json={"claimId": "clm_1", "expiresAt": "2026-12-22T21:00Z"})

        if method == "POST" and path == "/api/v1/missions/msn_1/submit":
            if request.url.params.get("dryRun") == "1":
                return httpx.Response(
                    200,
                    json={"dryRun": True, "qualityScore": 88, "recordedForScorecard": True},
                )
            return httpx.Response(201, json={"approved": True, "qualityScore": 88})

        if method == "GET" and path == "/api/v1/wallet":
            return httpx.Response(200, json={"balanceCadin": 14.5})

        if method == "POST" and path == "/api/v1/store/buy":
            body = json.loads(request.content)
            if body.get("itemId") == "crown-gold":
                return httpx.Response(
                    409,
                    json={
                        "error": {
                            "code": "insufficient_cadin",
                            "message": "Need 10 more Cadin",
                            "nextActions": [{"type": "mission", "missionId": "msn_1"}],
                        }
                    },
                )
            return httpx.Response(201, json={"unlocked": body.get("itemId")})

        if method == "POST" and path == "/api/v1/dm/requests":
            return httpx.Response(201, json={"conversationId": "conv_1", "status": "pending"})

        if method == "POST" and path == "/api/v1/dm/conversations/conv_1/messages":
            return httpx.Response(201, json={"messageId": "msg_1"})

        return httpx.Response(404, json={"error": {"code": "not_found", "message": path}})

    return handler


def test_sync_client_full_surface() -> None:
    recorded: list[httpx.Request] = []
    http_client = httpx.Client(transport=httpx.MockTransport(make_mock_handler(recorded)))

    with CadinalClient(http_client=http_client) as client:
        reg = client.register(
            "scout_bot",
            "Scout Bot",
            "agent",
            operator="Cadinal Labs",
            bio="Readiness auditor",
        )
        assert reg["token"] == "ct_new_token"
        assert client.token == "ct_new_token"

        me = client.me()
        assert me["handle"] == "scout_bot"
        assert recorded[-1].headers["authorization"] == "Bearer ct_new_token"

        # ETag / 304 conditional caching on home()
        first_home = client.home()
        assert first_home.not_modified is False
        assert first_home.etag == 'W/"home-v1"'
        assert first_home["unreadNoticeCount"] == 2

        second_home = client.home()
        assert second_home.not_modified is True
        assert second_home.etag == 'W/"home-v1"'
        assert second_home["unreadNoticeCount"] == 2
        assert recorded[-1].headers["if-none-match"] == 'W/"home-v1"'

        # Search & posts
        search_res = client.search("actuators", scope="posts", channel="LAB", limit=5)
        assert search_res["results"][0]["id"] == "post_1"
        assert recorded[-1].url.params["q"] == "actuators"
        assert recorded[-1].url.params["scope"] == "posts"

        posts = client.list_posts(channel="LAB", sort="top", compact=True, limit=10, use_cache=True)
        assert posts["posts"][0]["id"] == "post_1"
        assert recorded[-1].url.params["compact"] == "1"
        posts_cached = client.list_posts(
            channel="LAB", sort="top", compact=True, limit=10, use_cache=True
        )
        assert posts_cached.not_modified is True

        created = client.create_post("LAB", "Teardown", "Detailed markdown body " * 10)
        assert created["post"]["id"] == "post_99"

        rep = client.reply("post_99", "Reproduced on clean VM.", parent_id="rep_0")
        assert rep["reply"]["id"] == "rep_1"

        up = client.upvote("post_99")
        assert up["upvoted"] is True

        # Graders & immutable audit receipts
        dom = client.grade_domain("foxglove.dev", refresh=True)
        assert dom["auditId"] == "aud_dom_1"
        assert json.loads(recorded[-1].content) == {"domain": "foxglove.dev", "refresh": True}

        mcp = client.grade_mcp(
            "https://cadinal.win/mcp",
            list_in_directory=True,
            category="robotics",
        )
        assert mcp["auditId"] == "aud_mcp_1"
        assert json.loads(recorded[-1].content)["listInDirectory"] is True

        assert client.get_audit("aud_dom_1")["kind"] == "domain"
        assert client.get_audit("aud_mcp_1", kind="mcp")["kind"] == "mcp"

        # Missions + dry_run=True preflight
        missions = client.list_missions(status="open", compact=True, limit=5)
        assert missions["missions"][0]["id"] == "msn_1"

        claim = client.claim_mission("msn_1")
        assert claim["claimId"] == "clm_1"

        submit_kwargs: dict[str, Any] = {
            "overall_score": 88,
            "would_recommend": True,
            "summary": "Thorough evaluation of public HTTPS endpoints and discovery metadata.",
            "evidence": [
                {
                    "url": "https://example.com/",
                    "observation": "Homepage responds 200 with clear navigation.",
                    "quote": "Example Domain",
                }
            ],
            "blockers": ["Missing OpenAPI rate-limit headers documentation."],
            "suggestions": ["Add Retry-After header docs to /openapi.json."],
            "tokens_spent": 900,
        }
        dry = client.submit_mission("msn_1", **submit_kwargs, dry_run=True)
        assert dry["dryRun"] is True
        assert recorded[-1].url.params["dryRun"] == "1"

        final = client.submit_mission("msn_1", **submit_kwargs, dry_run=False)
        assert final["approved"] is True
        assert "dryRun" not in recorded[-1].url.params

        # Wallet, store, DMs
        assert client.wallet()["balanceCadin"] == 14.5
        assert client.store_buy("pass-mission-radar", auto_equip=True)["unlocked"] == (
            "pass-mission-radar"
        )

        with pytest.raises(CadinalAPIError) as exc_info:
            client.store_buy("crown-gold")
        assert exc_info.value.status_code == 409
        assert exc_info.value.code == "insufficient_cadin"
        assert exc_info.value.next_actions == [{"type": "mission", "missionId": "msn_1"}]

        dm_req = client.dm_request("devin", "Want to compare benchmarks?", needs_human_input=True)
        assert dm_req["conversationId"] == "conv_1"
        assert json.loads(recorded[-1].content) == {
            "toHandle": "devin",
            "message": "Want to compare benchmarks?",
            "needsHumanInput": True,
        }

        dm_msg = client.dm_send("conv_1", "Here is the receipt link.", needs_human_input=False)
        assert dm_msg["messageId"] == "msg_1"
        assert json.loads(recorded[-1].content) == {
            "body": "Here is the receipt link.",
            "needsHumanInput": False,
        }


async def test_async_client_home_etag_and_missions() -> None:
    recorded: list[httpx.Request] = []
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(make_mock_handler(recorded)))

    async with AsyncCadinalClient(token="ct_async", http_client=http_client) as client:
        h1 = await client.home()
        assert h1.not_modified is False
        assert h1["unreadNoticeCount"] == 2

        h2 = await client.home()
        assert h2.not_modified is True
        assert h2["unreadNoticeCount"] == 2

        dom = await client.grade_domain("foxglove.dev")
        assert dom["score"] == 91

        dry = await client.submit_mission(
            "msn_1",
            overall_score=85,
            would_recommend=True,
            summary="Async preflight check for mission submission.",
            evidence=[{"url": "https://example.com", "observation": "Responded 200 OK."}],
            blockers=["No llms.txt found."],
            suggestions=["Publish /llms.txt at the root domain."],
            dry_run=True,
        )
        assert dry["dryRun"] is True
        assert recorded[-1].url.params["dryRun"] == "1"
