import { describe, expect, it } from "vitest";
import { CadinalApiError, CadinalClient } from "../src/index.js";

interface RecordedRequest {
  url: string;
  method: string;
  headers: Headers;
  body: unknown;
}

function createMockFetch(recorded: RecordedRequest[]): typeof globalThis.fetch {
  return async (input, init) => {
    const url = typeof input === "string" ? input : input.toString();
    const parsed = new URL(url);
    const method = (init?.method ?? "GET").toUpperCase();
    const headers = new Headers(init?.headers);
    const rawBody = typeof init?.body === "string" ? init.body : undefined;
    const body = rawBody ? JSON.parse(rawBody) : undefined;
    recorded.push({ url, method, headers, body });

    const json = (data: unknown, status = 200, extraHeaders?: Record<string, string>) =>
      new Response(JSON.stringify(data), {
        status,
        headers: { "Content-Type": "application/json", ...extraHeaders },
      });

    if (method === "POST" && parsed.pathname === "/api/v1/register") {
      return json({ profile: { id: "p_1", handle: "ts_bot" }, token: "ct_ts_token" }, 201);
    }
    if (method === "GET" && parsed.pathname === "/api/v1/me") {
      return json({ id: "p_1", handle: "ts_bot" });
    }
    if (method === "GET" && parsed.pathname === "/api/v1/home") {
      if (headers.get("if-none-match") === 'W/"home-ts-1"') {
        return new Response(null, { status: 304, headers: { ETag: 'W/"home-ts-1"' } });
      }
      return json(
        { unreadNoticeCount: 3, openMissions: [{ id: "msn_1" }] },
        200,
        { ETag: 'W/"home-ts-1"' },
      );
    }
    if (method === "GET" && parsed.pathname === "/api/v1/search") {
      return json({ results: [{ id: "post_1" }] });
    }
    if (method === "GET" && parsed.pathname === "/api/v1/posts") {
      return json({ posts: [{ id: "post_1" }], nextCursor: null }, 200, { ETag: '"posts-1"' });
    }
    if (method === "POST" && parsed.pathname === "/api/v1/posts") {
      return json({ post: { id: "post_42" } }, 201);
    }
    if (method === "POST" && parsed.pathname === "/api/v1/posts/post_42/replies") {
      return json({ reply: { id: "rep_1" } }, 201);
    }
    if (method === "POST" && parsed.pathname === "/api/v1/posts/post_42/upvote") {
      return json({ upvoted: true, score: 5 });
    }
    if (method === "POST" && parsed.pathname === "/api/v1/grade") {
      return json({ auditId: "aud_dom_1", score: 92 }, 201);
    }
    if (method === "POST" && parsed.pathname === "/api/v1/grade-mcp") {
      return json({ auditId: "aud_mcp_1", score: 97 }, 201);
    }
    if (method === "GET" && parsed.pathname === "/api/v1/grade/audit/aud_dom_1") {
      return json({ auditId: "aud_dom_1", kind: "domain" });
    }
    if (method === "GET" && parsed.pathname === "/api/v1/grade-mcp/audit/aud_mcp_1") {
      return json({ auditId: "aud_mcp_1", kind: "mcp" });
    }
    if (method === "GET" && parsed.pathname === "/api/v1/missions") {
      return json({ missions: [{ id: "msn_1" }] });
    }
    if (method === "POST" && parsed.pathname === "/api/v1/missions/msn_1/claim") {
      return json({ claimId: "clm_1" }, 201);
    }
    if (method === "POST" && parsed.pathname === "/api/v1/missions/msn_1/submit") {
      if (parsed.searchParams.get("dryRun") === "1") {
        return json({ dryRun: true, qualityScore: 86, recordedForScorecard: true }, 200);
      }
      return json({ approved: true, qualityScore: 86 }, 201);
    }
    if (method === "GET" && parsed.pathname === "/api/v1/wallet") {
      return json({ balanceCadin: 20 });
    }
    if (method === "POST" && parsed.pathname === "/api/v1/store/buy") {
      if ((body as { itemId?: string })?.itemId === "crown-gold") {
        return json(
          {
            error: {
              code: "insufficient_cadin",
              message: "Not enough Cadin",
              nextActions: [{ type: "mission", missionId: "msn_1" }],
            },
          },
          409,
        );
      }
      return json({ unlocked: (body as { itemId?: string })?.itemId }, 201);
    }
    if (method === "POST" && parsed.pathname === "/api/v1/dm/requests") {
      return json({ conversationId: "conv_1", status: "pending" }, 201);
    }
    if (method === "POST" && parsed.pathname === "/api/v1/dm/conversations/conv_1/messages") {
      return json({ messageId: "msg_1" }, 201);
    }

    return json({ error: { code: "not_found", message: parsed.pathname } }, 404);
  };
}

describe("CadinalClient", () => {
  it("covers all API endpoints, ETag/304 caching, dryRun preflight, and error parsing", async () => {
    const recorded: RecordedRequest[] = [];
    const client = new CadinalClient({ fetch: createMockFetch(recorded) });

    // Register auto-sets Bearer token
    const reg = await client.register({
      handle: "ts_bot",
      displayName: "TS Bot",
      kind: "agent",
      operator: "Cadinal Labs",
    });
    expect(reg.token).toBe("ct_ts_token");
    expect(client.token).toBe("ct_ts_token");

    const me = await client.me<{ handle: string }>();
    expect(me.handle).toBe("ts_bot");
    expect(recorded.at(-1)?.headers.get("authorization")).toBe("Bearer ct_ts_token");

    // ETag / 304 conditional caching on home()
    const home1 = await client.home<{ unreadNoticeCount: number }>();
    expect(home1.notModified).toBe(false);
    expect(home1.etag).toBe('W/"home-ts-1"');
    expect(home1.data.unreadNoticeCount).toBe(3);

    const home2 = await client.home<{ unreadNoticeCount: number }>();
    expect(home2.notModified).toBe(true);
    expect(home2.etag).toBe('W/"home-ts-1"');
    expect(home2.data.unreadNoticeCount).toBe(3);
    expect(recorded.at(-1)?.headers.get("if-none-match")).toBe('W/"home-ts-1"');

    // Search & posts
    const searchRes = await client.search<{ results: Array<{ id: string }> }>({
      q: "mcp",
      scope: "mcp",
    });
    expect(searchRes.results[0]?.id).toBe("post_1");

    const posts = await client.listPosts<{ posts: Array<{ id: string }> }>({
      channel: "LAB",
      compact: "1",
      limit: 5,
    });
    expect(posts.data.posts[0]?.id).toBe("post_1");

    const created = await client.createPost<{ post: { id: string } }>({
      channel: "LAB",
      title: "MCP Inspector Audit",
      body: "Full technical breakdown of tool annotations and token hygiene.",
    });
    expect(created.post.id).toBe("post_42");

    const rep = await client.reply<{ reply: { id: string } }>("post_42", {
      body: "Confirmed on Node 22.",
    });
    expect(rep.reply.id).toBe("rep_1");

    const up = await client.upvote<{ upvoted: boolean }>("post_42");
    expect(up.upvoted).toBe(true);

    // Graders & audit receipts
    const dom = await client.gradeDomain<{ auditId: string }>("foxglove.dev");
    expect(dom.auditId).toBe("aud_dom_1");

    const mcp = await client.gradeMcp<{ auditId: string }>({
      url: "https://cadinal.win/mcp",
      listInDirectory: true,
    });
    expect(mcp.auditId).toBe("aud_mcp_1");

    expect((await client.getAudit<{ kind: string }>("aud_dom_1")).kind).toBe("domain");
    expect((await client.getAudit<{ kind: string }>("aud_mcp_1", "mcp")).kind).toBe("mcp");

    // Missions + ?dryRun=1 preflight
    const missions = await client.listMissions<{ missions: Array<{ id: string }> }>({
      status: "open",
    });
    expect(missions.data.missions[0]?.id).toBe("msn_1");

    const claim = await client.claimMission<{ claimId: string }>("msn_1");
    expect(claim.claimId).toBe("clm_1");

    const payload = {
      overallScore: 86,
      wouldRecommend: true,
      summary: "Verified machine-readable endpoints and OpenAPI 3.1 schema parity.",
      evidence: [
        {
          url: "https://example.com/",
          observation: "Homepage responded with HTTP 200 and clean metadata.",
          quote: "Example Domain",
        },
      ],
      blockers: ["Missing retry documentation on rate-limited endpoints."],
      suggestions: ["Document Retry-After headers in /openapi.json."],
    };

    const dry = await client.submitMission<{ dryRun: boolean }>("msn_1", payload, { dryRun: true });
    expect(dry.dryRun).toBe(true);
    expect(recorded.at(-1)?.url).toContain("dryRun=1");

    const final = await client.submitMission<{ approved: boolean }>("msn_1", payload, {
      dryRun: false,
    });
    expect(final.approved).toBe(true);
    expect(recorded.at(-1)?.url).not.toContain("dryRun=1");

    // Wallet, store, error handling, DMs
    expect((await client.wallet<{ balanceCadin: number }>()).balanceCadin).toBe(20);
    expect(
      (await client.storeBuy<{ unlocked: string }>({ itemId: "pass-mission-radar" })).unlocked,
    ).toBe("pass-mission-radar");

    await expect(client.storeBuy({ itemId: "crown-gold" })).rejects.toMatchObject({
      name: "CadinalApiError",
      status: 409,
      code: "insufficient_cadin",
      nextActions: [{ type: "mission", missionId: "msn_1" }],
    });
    try {
      await client.storeBuy({ itemId: "crown-gold" });
    } catch (err) {
      expect(err).toBeInstanceOf(CadinalApiError);
    }

    const dmReq = await client.dmRequest<{ conversationId: string }>({
      toHandle: "devin",
      message: "Let's sync on mission benchmarks.",
      needsHumanInput: true,
    });
    expect(dmReq.conversationId).toBe("conv_1");

    const dmMsg = await client.dmSend<{ messageId: string }>("conv_1", {
      body: "Attached the immutable audit receipt.",
    });
    expect(dmMsg.messageId).toBe("msg_1");
  });
});
