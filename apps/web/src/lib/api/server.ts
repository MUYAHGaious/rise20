import createClient from "openapi-fetch";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { components, paths } from "./schema";

type Me = components["schemas"]["Me"];

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
const STAFF = new Set(["moderator", "administrator", "super_administrator"]);

/** API client for server rendering. Forwards the member's cookies; used for reads only. */
export async function serverApi() {
  const jar = await cookies();
  return createClient<paths>({
    baseUrl: API_INTERNAL_URL,
    headers: { cookie: jar.toString() },
    cache: "no-store",
  });
}

/** The signed-in member, or null when signed out/unverified. Never redirects. */
export async function getOptionalMember(): Promise<Me | null> {
  try {
    const api = await serverApi();
    const { data } = await api.GET("/api/v1/me");
    return data ?? null;
  } catch {
    return null;
  }
}

/** The signed-in member, or a redirect to sign-in. */
export async function requireMember(): Promise<{ api: Awaited<ReturnType<typeof serverApi>>; me: Me }> {
  const api = await serverApi();
  const { data, response } = await api.GET("/api/v1/me");
  if (!data) {
    redirect(response.status === 403 ? "/sign-in?notice=verify" : "/sign-in");
  }
  return { api, me: data };
}

/** A signed-in moderator or administrator, or a redirect. */
export async function requireStaff() {
  const found = await requireMember();
  if (!STAFF.has(found.me.role)) redirect("/home");
  return found;
}

/** Administrator-only console sections; moderators are sent back to the overview. */
export async function requireAdmin() {
  const found = await requireStaff();
  if (!isAdmin(found.me.role)) redirect("/admin");
  return found;
}

export function isStaff(role: string): boolean {
  return STAFF.has(role);
}

export function isAdmin(role: string): boolean {
  return role === "administrator" || role === "super_administrator";
}
