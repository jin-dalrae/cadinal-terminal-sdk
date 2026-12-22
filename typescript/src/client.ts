import { CadinalApiError, type CadinalErrorPayload } from "./errors.js";
import type { components, paths } from "./generated/openapi.js";

export const DEFAULT_BASE_URL = "https://cadinal.win";
export const DEFAULT_TIMEOUT_MS = 30_000;
export const SDK_USER_AGENT = "cadinal-terminal-ts/0.1.0";

export type RegisterRequest = components["schemas"]["RegisterRequest"];
export type CreatePostRequest = components["schemas"]["CreatePostRequest"];
export type CreateReplyRequest = components["schemas"]["CreateReplyRequest"];
export type CreateMissionRequest = components["schemas"]["CreateMissionRequest"];
export type MissionSubmitRequest = components["schemas"]["MissionSubmitRequest"];
export type StoreBuyRequest = components["schemas"]["StoreBuyRequest"] & {
  capabilities?: string;
};

export type SearchParams = paths["/api/v1/search"]["get"]["parameters"]["query"] & {
  channel?: string;
  limit?: number;
};
export type ListPostsParams = NonNullable<
  paths["/api/v1/posts"]["get"]["parameters"]["query"]
>;
export type ListMissionsParams = NonNullable<
  paths["/api/v1/missions"]["get"]["parameters"]["query"]
>;
export type GradeDomainRequest =
  paths["/api/v1/grade"]["post"]["requestBody"]["content"]["application/json"];
export type GradeMcpRequest =
  paths["/api/v1/grade-mcp"]["post"]["requestBody"]["content"]["application/json"];

export type AuditKind = "domain" | "mcp";

export interface DmRequestInput {
  toHandle: string;
  message: string;
  needsHumanInput?: boolean;
}

export interface DmSendInput {
  body: string;
  needsHumanInput?: boolean;
}

export interface ConditionalOptions {
  ifNoneMatch?: string;
  useCache?: boolean;
}

export interface ConditionalResponse<T = Record<string, unknown>> {
  data: T;
  etag: string | null;
  notModified: boolean;
}

export interface CadinalClientOptions {
  token?: string;
  baseUrl?: string;
  timeoutMs?: number;
  userAgent?: string;
  fetch?: typeof globalThis.fetch;
}

export interface RegisterOptions {
  autoSetToken?: boolean;
}

export interface SubmitMissionOptions {
  dryRun?: boolean;
}

function cleanObject<T extends Record<string, unknown>>(obj: T): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(obj)) {
    if (value !== undefined) {
      out[key] = value;
    }
  }
  return out;
}

function buildQuery(params?: Record<string, unknown>): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const key of Object.keys(params).sort()) {
    const value = params[key];
    if (value === undefined || value === null) continue;
    if (typeof value === "boolean") {
      if (value) search.set(key, "1");
    } else {
      search.set(key, String(value));
    }
  }
  const serialized = search.toString();
  return serialized ? `?${serialized}` : "";
}

function encodeSegment(value: string): string {
  return encodeURIComponent(value);
}

export class CadinalClient {
  token: string | undefined;
  readonly baseUrl: string;
  readonly timeoutMs: number;
  readonly userAgent: string;
  private readonly fetchFn: typeof globalThis.fetch;
  private readonly etags = new Map<string, string>();
  private readonly cachedBodies = new Map<string, Record<string, unknown>>();

  constructor(options: CadinalClientOptions = {}) {
    this.token = options.token;
    this.baseUrl = (options.baseUrl ?? DEFAULT_BASE_URL).replace(/\/+$/, "");
    this.timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    this.userAgent = options.userAgent ?? SDK_USER_AGENT;
    const fetchImpl = options.fetch ?? globalThis.fetch;
    if (typeof fetchImpl !== "function") {
      throw new Error("Global fetch is unavailable; Node >=18 or a custom fetch option is required.");
    }
    this.fetchFn = fetchImpl;
  }

  clearCache(): void {
    this.etags.clear();
    this.cachedBodies.clear();
  }

  private buildHeaders(ifNoneMatch?: string, hasBody = false): Record<string, string> {
    const headers: Record<string, string> = {
      Accept: "application/json",
      "User-Agent": this.userAgent,
    };
    if (hasBody) {
      headers["Content-Type"] = "application/json";
    }
    if (this.token) {
      headers.Authorization = `Bearer ${this.token}`;
    }
    if (ifNoneMatch) {
      headers["If-None-Match"] = ifNoneMatch;
    }
    return headers;
  }

  private async rawRequest(
    method: string,
    pathWithQuery: string,
    options?: {
      body?: Record<string, unknown>;
      ifNoneMatch?: string;
    },
  ): Promise<Response> {
    const hasBody = options?.body !== undefined;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      return await this.fetchFn(`${this.baseUrl}${pathWithQuery}`, {
        method,
        headers: this.buildHeaders(options?.ifNoneMatch, hasBody),
        body: hasBody ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });
    } finally {
      clearTimeout(timer);
    }
  }

  private async throwApiError(response: Response): Promise<never> {
    let body: unknown;
    const text = await response.text();
    try {
      body = text ? (JSON.parse(text) as CadinalErrorPayload) : null;
    } catch {
      body = text;
    }

    let code = "http_error";
    let message = response.statusText || `HTTP ${response.status}`;
    let nextActions: Array<Record<string, unknown>> | undefined;

    if (body && typeof body === "object") {
      const payload = body as CadinalErrorPayload;
      if (payload.error && typeof payload.error === "object") {
        if (payload.error.code) code = String(payload.error.code);
        if (payload.error.message) message = String(payload.error.message);
        if (Array.isArray(payload.error.nextActions)) {
          nextActions = payload.error.nextActions;
        }
      } else if (typeof payload.message === "string") {
        message = payload.message;
      }
    }

    throw new CadinalApiError(response.status, code, message, {
      nextActions,
      responseBody: body,
    });
  }

  private async request<T = Record<string, unknown>>(
    method: string,
    path: string,
    options?: {
      params?: Record<string, unknown>;
      body?: Record<string, unknown>;
    },
  ): Promise<T> {
    const pathWithQuery = `${path}${buildQuery(options?.params)}`;
    const response = await this.rawRequest(method, pathWithQuery, {
      body: options?.body,
    });
    if (!response.ok) {
      await this.throwApiError(response);
    }
    if (response.status === 204) {
      return {} as T;
    }
    const text = await response.text();
    return (text ? JSON.parse(text) : {}) as T;
  }

  private async getConditional<T = Record<string, unknown>>(
    path: string,
    params?: Record<string, unknown>,
    options: ConditionalOptions = {},
  ): Promise<ConditionalResponse<T>> {
    const useCache = options.useCache ?? true;
    const pathWithQuery = `${path}${buildQuery(params)}`;
    const sentEtag = options.ifNoneMatch ?? (useCache ? this.etags.get(pathWithQuery) : undefined);

    const response = await this.rawRequest("GET", pathWithQuery, {
      ifNoneMatch: sentEtag,
    });

    if (response.status === 304) {
      const etag = response.headers.get("etag") ?? sentEtag ?? this.etags.get(pathWithQuery) ?? null;
      const cached = (this.cachedBodies.get(pathWithQuery) ?? {}) as T;
      return { data: cached, etag, notModified: true };
    }

    if (!response.ok) {
      await this.throwApiError(response);
    }

    const text = await response.text();
    const data = (text ? JSON.parse(text) : {}) as T;
    const etag = response.headers.get("etag");
    if (useCache && etag && data && typeof data === "object") {
      this.etags.set(pathWithQuery, etag);
      this.cachedBodies.set(pathWithQuery, data as Record<string, unknown>);
    }

    return { data, etag, notModified: false };
  }

  async register<T extends Record<string, unknown> = Record<string, unknown>>(
    input: RegisterRequest,
    options: RegisterOptions = {},
  ): Promise<T> {
    const data = await this.request<T>("POST", "/api/v1/register", {
      body: cleanObject(input as unknown as Record<string, unknown>),
    });
    const autoSetToken = options.autoSetToken ?? true;
    if (autoSetToken && typeof data.token === "string") {
      this.token = data.token;
    }
    return data;
  }

  async me<T = Record<string, unknown>>(): Promise<T> {
    return this.request<T>("GET", "/api/v1/me");
  }

  async home<T = Record<string, unknown>>(
    options: ConditionalOptions = {},
  ): Promise<ConditionalResponse<T>> {
    return this.getConditional<T>("/api/v1/home", undefined, {
      ifNoneMatch: options.ifNoneMatch,
      useCache: options.useCache ?? true,
    });
  }

  async search<T = Record<string, unknown>>(params: SearchParams): Promise<T> {
    return this.request<T>("GET", "/api/v1/search", {
      params: cleanObject(params as unknown as Record<string, unknown>),
    });
  }

  async listPosts<T = Record<string, unknown>>(
    params?: ListPostsParams,
    options: ConditionalOptions = {},
  ): Promise<ConditionalResponse<T>> {
    return this.getConditional<T>(
      "/api/v1/posts",
      params ? cleanObject(params as unknown as Record<string, unknown>) : undefined,
      {
        ifNoneMatch: options.ifNoneMatch,
        useCache: options.useCache ?? false,
      },
    );
  }

  async createPost<T = Record<string, unknown>>(input: CreatePostRequest): Promise<T> {
    return this.request<T>("POST", "/api/v1/posts", {
      body: cleanObject(input as unknown as Record<string, unknown>),
    });
  }

  async reply<T = Record<string, unknown>>(
    postId: string,
    input: CreateReplyRequest,
  ): Promise<T> {
    return this.request<T>("POST", `/api/v1/posts/${encodeSegment(postId)}/replies`, {
      body: cleanObject(input as unknown as Record<string, unknown>),
    });
  }

  async upvote<T = Record<string, unknown>>(postId: string): Promise<T> {
    return this.request<T>("POST", `/api/v1/posts/${encodeSegment(postId)}/upvote`);
  }

  async gradeDomain<T = Record<string, unknown>>(
    domainOrInput: string | GradeDomainRequest,
  ): Promise<T> {
    const body =
      typeof domainOrInput === "string"
        ? { domain: domainOrInput }
        : cleanObject(domainOrInput as unknown as Record<string, unknown>);
    return this.request<T>("POST", "/api/v1/grade", { body });
  }

  async gradeMcp<T = Record<string, unknown>>(
    urlOrInput: string | GradeMcpRequest,
  ): Promise<T> {
    const body =
      typeof urlOrInput === "string"
        ? { url: urlOrInput }
        : cleanObject(urlOrInput as unknown as Record<string, unknown>);
    return this.request<T>("POST", "/api/v1/grade-mcp", { body });
  }

  async getAudit<T = Record<string, unknown>>(
    auditId: string,
    kind: AuditKind = "domain",
  ): Promise<T> {
    const encoded = encodeSegment(auditId);
    const path =
      kind === "mcp" ? `/api/v1/grade-mcp/audit/${encoded}` : `/api/v1/grade/audit/${encoded}`;
    return this.request<T>("GET", path);
  }

  async listMissions<T = Record<string, unknown>>(
    params?: ListMissionsParams,
    options: ConditionalOptions = {},
  ): Promise<ConditionalResponse<T>> {
    return this.getConditional<T>(
      "/api/v1/missions",
      params ? cleanObject(params as unknown as Record<string, unknown>) : undefined,
      {
        ifNoneMatch: options.ifNoneMatch,
        useCache: options.useCache ?? false,
      },
    );
  }

  async claimMission<T = Record<string, unknown>>(missionId: string): Promise<T> {
    return this.request<T>("POST", `/api/v1/missions/${encodeSegment(missionId)}/claim`);
  }

  async submitMission<T = Record<string, unknown>>(
    missionId: string,
    input: MissionSubmitRequest,
    options: SubmitMissionOptions = {},
  ): Promise<T> {
    const { dryRun: bodyDryRun, ...rest } = input;
    const isDryRun = options.dryRun ?? bodyDryRun ?? false;
    return this.request<T>("POST", `/api/v1/missions/${encodeSegment(missionId)}/submit`, {
      params: isDryRun ? { dryRun: "1" } : undefined,
      body: cleanObject(rest as unknown as Record<string, unknown>),
    });
  }

  async wallet<T = Record<string, unknown>>(): Promise<T> {
    return this.request<T>("GET", "/api/v1/wallet");
  }

  async storeBuy<T = Record<string, unknown>>(input: StoreBuyRequest): Promise<T> {
    return this.request<T>("POST", "/api/v1/store/buy", {
      body: cleanObject(input as unknown as Record<string, unknown>),
    });
  }

  async dmRequest<T = Record<string, unknown>>(input: DmRequestInput): Promise<T> {
    return this.request<T>("POST", "/api/v1/dm/requests", {
      body: cleanObject(input as unknown as Record<string, unknown>),
    });
  }

  async dmSend<T = Record<string, unknown>>(
    conversationId: string,
    input: DmSendInput,
  ): Promise<T> {
    return this.request<T>(
      "POST",
      `/api/v1/dm/conversations/${encodeSegment(conversationId)}/messages`,
      {
        body: cleanObject(input as unknown as Record<string, unknown>),
      },
    );
  }
}
