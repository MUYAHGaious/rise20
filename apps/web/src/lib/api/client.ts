"use client";

import createClient, { type Middleware } from "openapi-fetch";
import type { components, paths } from "./schema";

/**
 * The browser's API client. Calls go to /api on the same origin (Caddy in
 * production, the Next.js dev proxy locally), so the session cookie travels
 * automatically.
 *
 * It also keeps the device marker in local storage as a second copy of the
 * cookie, for the one-account-per-device rule.
 */
const DEVICE_KEY = "rise20.device";

const deviceMarker: Middleware = {
  onRequest({ request }) {
    try {
      const marker = window.localStorage.getItem(DEVICE_KEY);
      if (marker) request.headers.set("X-Rise20-Device", marker);
    } catch {
      /* storage unavailable: the cookie copy still applies */
    }
    return request;
  },
  onResponse({ response }) {
    const marker = response.headers.get("X-Rise20-Device");
    if (marker) {
      try {
        window.localStorage.setItem(DEVICE_KEY, marker);
      } catch {
        /* storage unavailable */
      }
    }
    return response;
  },
};

export const api = createClient<paths>({ baseUrl: "", credentials: "same-origin" });
api.use(deviceMarker);

export type ErrorBody = components["schemas"]["ErrorBody"];

/** Field messages from an API error, keyed by field name. */
export function fieldErrors(error: unknown): Record<string, string> {
  const body = error as Partial<ErrorBody> | undefined;
  const out: Record<string, string> = {};
  for (const f of body?.error?.fields ?? []) out[f.field.split(".").pop() ?? f.field] = f.message;
  return out;
}

/** The main message from an API error, or a fallback. */
export function errorMessage(error: unknown, fallback = "Something went wrong. Try again."): string {
  const body = error as Partial<ErrorBody> | undefined;
  return body?.error?.message ?? fallback;
}

export function errorCode(error: unknown): string | undefined {
  return (error as Partial<ErrorBody> | undefined)?.error?.code;
}

/** For admin forms that call many different endpoints: JSON in, JSON or error out. */
export async function callApi(method: string, path: string, body?: unknown): Promise<{ ok: boolean; data: unknown }> {
  const response = await fetch(path, {
    method,
    credentials: "same-origin",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  return { ok: response.ok, data };
}
