import createClient from "openapi-fetch";

import { notifyIfUnauthorized, withCsrf } from "./auth";
import type { components, paths } from "./schema";

// Typed client generated from web/openapi.json (contract-first, ADR-0010): `npm run gen:api`.
// `fetch` is looked up per request (so tests can intercept it) and URLs are absolute.
export const api = createClient<paths>({
  baseUrl: typeof window === "undefined" ? "" : window.location.origin,
  fetch: async (request: Request) => {
    const response = await globalThis.fetch(withCsrf(request));
    notifyIfUnauthorized(request, response);
    return response;
  },
});

export type Schemas = components["schemas"];

/** An RFC 9457 problem returned by the API, or a network failure. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  /** `errors[]` of a 422: field path → message. */
  readonly fieldErrors: Readonly<Record<string, string>>;

  constructor(status: number, message: string, code: string, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fieldErrors = fieldErrors;
  }
}

interface FetchResult<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

/** Resolves to the response body, or throws `ApiError` with the problem's detail. */
export async function call<T>(request: Promise<FetchResult<T>>): Promise<T> {
  const { data, error, response } = await request;
  if (error !== undefined || data === undefined) {
    throw new ApiError(response.status, readField(error, "detail"), readField(error, "code"), readErrors(error));
  }
  return data;
}

/** For endpoints without a JSON body (204): throws `ApiError` on failure. */
export async function callEmpty(request: Promise<FetchResult<unknown>>): Promise<void> {
  const { error, response } = await request;
  if (!response.ok) {
    throw new ApiError(response.status, readField(error, "detail") || response.statusText, readField(error, "code"), readErrors(error));
  }
}

function readField(value: unknown, field: string): string {
  if (typeof value === "object" && value !== null && field in value) {
    const found: unknown = Reflect.get(value, field);
    return typeof found === "string" ? found : JSON.stringify(found);
  }
  return "";
}

function readErrors(value: unknown): Record<string, string> {
  const list: unknown = typeof value === "object" && value !== null ? Reflect.get(value, "errors") : undefined;
  const result: Record<string, string> = {};
  if (!Array.isArray(list)) return result;
  for (const item of list) {
    const path = readField(item, "path");
    if (path) result[path] = readField(item, "message");
  }
  return result;
}
