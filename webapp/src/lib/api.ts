import type { ApiErrorBody, SimRequest, SimResponse } from "../types/api";

const API_BASE = (import.meta.env.VITE_SIM_API_BASE ?? "").replace(/\/+$/, "");

export class SimApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(message: string, code: string, status: number) {
    super(message);
    this.name = "SimApiError";
    this.code = code;
    this.status = status;
  }
}

export async function simulateMatch(
  request: SimRequest,
  options: { signal?: AbortSignal } = {},
): Promise<SimResponse> {
  const response = await fetch(`${API_BASE}/api/simulate`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(request),
    signal: options.signal,
  });

  if (!response.ok) {
    let body: ApiErrorBody = {};
    try {
      body = (await response.json()) as ApiErrorBody;
    } catch {
      // Fall through to a status-based message.
    }
    const code = body.error?.code ?? `HTTP_${response.status}`;
    const detail =
      body.error?.detail ??
      (response.status === 504 ? "The manor took too long to resolve this match." : "Simulation failed.");
    throw new SimApiError(detail, code, response.status);
  }

  return (await response.json()) as SimResponse;
}
