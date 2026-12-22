export interface CadinalErrorPayload {
  error?: {
    code?: string;
    message?: string;
    nextActions?: Array<Record<string, unknown>>;
  };
  message?: string;
}

export class CadinalError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "CadinalError";
  }
}

export class CadinalApiError extends CadinalError {
  readonly status: number;
  readonly code: string;
  readonly nextActions: Array<Record<string, unknown>>;
  readonly responseBody: unknown;

  constructor(
    status: number,
    code: string,
    message: string,
    options?: {
      nextActions?: Array<Record<string, unknown>>;
      responseBody?: unknown;
    },
  ) {
    super(`[${status}] ${code}: ${message}`);
    this.name = "CadinalApiError";
    this.status = status;
    this.code = code;
    this.nextActions = options?.nextActions ?? [];
    this.responseBody = options?.responseBody;
  }
}
