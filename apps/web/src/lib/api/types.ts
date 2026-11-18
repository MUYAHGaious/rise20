/**
 * Named shortcuts for API schema types. The source of truth is
 * docs/api/openapi.yaml; regenerate schema.d.ts with `pnpm api:types`.
 */
import type { components } from "./schema";

type Schemas = components["schemas"];

export type SeatView = Schemas["SeatView"];
export type SeatStatus = SeatView["status"];
export type Role = Schemas["Role"];
export type Branch = Schemas["Branch"];
export type BoardView = Schemas["BoardView"];
export type MemberRef = Schemas["MemberRef"];
export type MemberCard = Schemas["MemberCard"];
export type DashboardSummary = Schemas["DashboardSummary"];
export type Journey = Schemas["Journey"];
export type JourneyLevel = Schemas["JourneyLevel"];
export type ActivityItem = Schemas["ActivityItem"];
export type MessageOut = Schemas["MessageOut"];
export type NotificationOut = Schemas["NotificationOut"];
export type PrivacySettings = Schemas["PrivacySettings"];
export type Me = Schemas["Me"];
export type AdminOverview = Schemas["AdminOverview"];
export type Visibility = PrivacySettings["phone"];
