/**
 * Fictional data for the clickable prototype (PRD §25: "Use fictional seed data
 * for the first demonstration"). Shapes match the API contract exactly.
 */
import type {
  ActivityItem,
  AdminOverview,
  BoardView,
  DashboardSummary,
  Journey,
  MemberCard,
  MessageOut,
  NotificationOut,
  PrivacySettings,
  Role,
  SeatStatus,
  SeatView,
} from "@/lib/api/types";
import { BRANCH_LABEL, ROLE_LABEL, STATUS_LABEL, shortName } from "@/lib/board";

const LEVEL = { code: "GENESIS", display_name: "GENESIS" };
const GROUP = { id: "019a8c1e-0000-7000-8000-000000000001", name: "GENESIS Board 1", level: LEVEL };

type Occupant = {
  name: string;
  initials: string;
  status: Exclude<SeatStatus, "open">;
  review?: string;
};

/** Seat index → occupant. Seats 10 and 13 are open. */
const OCCUPANTS: Record<number, Occupant> = {
  1: { name: "Esther Mbah", initials: "EM", status: "confirmed", review: "Member welcomed" },
  2: { name: "Joel Fon", initials: "JF", status: "confirmed", review: "Member welcomed" },
  3: { name: "Clarisse Ewane", initials: "CE", status: "confirmed", review: "Member welcomed" },
  4: { name: "Brice Nana", initials: "BN", status: "confirmed", review: "Profile reviewed" },
  5: { name: "Linda Achu", initials: "LA", status: "confirmed", review: "Profile reviewed" },
  6: { name: "Samuel Tchoua", initials: "ST", status: "confirmed", review: "Profile reviewed" },
  7: { name: "Aïcha Bello", initials: "AB", status: "pending", review: "Profile reviewed" },
  8: { name: "Kevin Ngu", initials: "KN", status: "confirmed", review: "Member welcomed" },
  9: { name: "Prisca Manga", initials: "PM", status: "confirmed", review: "Member welcomed" },
  11: { name: "Yves Ondoa", initials: "YO", status: "pending", review: "Member welcomed" },
  12: { name: "Grâce Atangana", initials: "GA", status: "pending", review: "Member welcomed" },
  14: { name: "Junior Tabi", initials: "JT", status: "declined", review: "Profile reviewed" },
  15: { name: "Mireille Ebode", initials: "ME", status: "confirmed", review: "Member welcomed" },
};

export const CURRENT_MEMBER_SEAT = 9;

function memberId(index: number): string {
  return `019a8c1e-0000-7000-8000-${String(index).padStart(12, "0")}`;
}

function seatShape(index: number): Pick<SeatView, "role" | "branch" | "tier" | "position" | "of"> {
  const tier = Math.floor(Math.log2(index));
  const role: Role = (["legend", "guide", "builder", "spark"] as const)[tier] ?? "spark";
  if (tier === 0) return { role, branch: "centre", tier, position: 1, of: 1 };
  const start = 2 ** tier;
  const perBranch = start / 2;
  const offset = index - start;
  return {
    role,
    branch: offset < perBranch ? "left" : "right",
    tier,
    position: (offset % perBranch) + 1,
    of: perBranch,
  };
}

function seat(index: number): SeatView {
  const shape = seatShape(index);
  const who = OCCUPANTS[index];
  const where =
    shape.branch === "centre"
      ? ROLE_LABEL[shape.role]
      : `${BRANCH_LABEL[shape.branch]}, ${ROLE_LABEL[shape.role]} ${shape.position} of ${shape.of}`;
  if (!who) {
    return {
      index,
      ...shape,
      status: "open",
      occupant: null,
      review: null,
      accessible_label: `${where}: ${STATUS_LABEL.open}`,
    };
  }
  const review = who.review ? { type_name: who.review, status: who.status } : null;
  return {
    index,
    ...shape,
    status: who.status,
    occupant: { member_id: memberId(index), display_name: who.name, initials: who.initials },
    review,
    accessible_label: `${where}: ${shortName(who.name)} (${who.initials}), ${
      review ? `${review.type_name}: ${STATUS_LABEL[who.status].toLowerCase()}` : STATUS_LABEL[who.status]
    }`,
  };
}

export const board: BoardView = {
  group: GROUP,
  seats: Array.from({ length: 15 }, (_, i) => seat(i + 1)),
  my_seat_index: CURRENT_MEMBER_SEAT,
};

/** What a member card shows depends on what each member chose to share. */
const SHARED: Record<number, Partial<MemberCard["contact"]> & { country?: string }> = {
  1: { whatsapp_url: "https://wa.me/237690000101", email: "esther.mbah@example.test", country: "Cameroon" },
  2: { phone: "+237 690 00 01 02", country: "Cameroon" },
  4: { whatsapp_url: "https://wa.me/237690000104", country: "Cameroon" },
  8: { email: "kevin.ngu@example.test" },
  15: { phone: "+237 690 00 01 15", whatsapp_url: "https://wa.me/237690000115", country: "Gabon" },
};

export function memberCard(index: number): MemberCard | null {
  const s = board.seats[index - 1];
  if (!s?.occupant) return null;
  const shared = SHARED[index] ?? {};
  const { country, ...contact } = shared;
  return {
    member_id: s.occupant.member_id,
    display_name: s.occupant.display_name,
    username: s.occupant.display_name.toLowerCase().replace(/[^a-z]+/g, "_"),
    initials: s.occupant.initials,
    role: s.role,
    level: LEVEL,
    group: GROUP,
    seat_status: s.status,
    country: country ?? null,
    contact: { phone: null, whatsapp_url: null, email: null, ...contact },
  };
}

export const journey: Journey = {
  levels: [
    { code: "GENESIS", display_name: "GENESIS", state: "current" },
    { code: "IGNITE", display_name: "IGNITE", state: "upcoming" },
    { code: "ASCEND", display_name: "ASCEND", state: "upcoming" },
    { code: "SUMMIT", display_name: "SUMMIT", state: "upcoming" },
    { code: "APEX", display_name: "APEX", state: "upcoming" },
  ],
  history: [{ level: LEVEL, changed_at: "2026-11-02T09:14:00Z", reason: null }],
};

export const dashboard: DashboardSummary = {
  display_name: "Prisca Manga",
  initials: "PM",
  account_status: "active",
  email_verified: true,
  level: LEVEL,
  role: "spark",
  group: GROUP,
  seat_status: "confirmed",
  unread_notifications: 3,
  unread_chat: 5,
  journey,
};

export const activity: ActivityItem[] = [
  { id: "a1", event_type: "review.confirmed", params: { review: "Member welcomed", by: "Esther M." }, created_at: "2026-11-17T16:40:00Z" },
  { id: "a2", event_type: "chat.message", params: { from: "Joel F.", board: "GENESIS Board 1" }, created_at: "2026-11-17T14:05:00Z" },
  { id: "a3", event_type: "announcement", params: { title: "Community guidelines updated" }, created_at: "2026-11-16T10:00:00Z" },
  { id: "a4", event_type: "group.assigned", params: { board: "GENESIS Board 1", role: "Spark" }, created_at: "2026-11-02T09:14:00Z" },
];

export const ACTIVITY_TEXT: Record<string, (p: Record<string, string>) => string> = {
  "review.confirmed": (p) => `${p.by} confirmed “${p.review}” for you`,
  "chat.message": (p) => `New message from ${p.from} in ${p.board} chat`,
  announcement: (p) => `Announcement: ${p.title}`,
  "group.assigned": (p) => `You were placed on ${p.board} as a ${p.role}`,
};

export const notifications: NotificationOut[] = [
  { id: "n1", event_type: "review.confirmed", title: "Review confirmed", body: "Esther M. confirmed “Member welcomed” for you.", params: {}, read: false, created_at: "2026-11-17T16:40:00Z" },
  { id: "n2", event_type: "chat.message", title: "5 new messages", body: "GENESIS Board 1 chat has new messages.", params: {}, read: false, created_at: "2026-11-17T14:05:00Z" },
  { id: "n3", event_type: "security.new_sign_in", title: "New sign-in", body: "Your account was signed in on Chrome, Android.", params: {}, read: false, created_at: "2026-11-17T07:22:00Z" },
  { id: "n4", event_type: "announcement", title: "Community guidelines updated", body: "Please take a minute to read the updated guidelines.", params: {}, read: true, created_at: "2026-11-16T10:00:00Z" },
  { id: "n5", event_type: "account.verified", title: "Email verified", body: "Thanks — your email address is confirmed.", params: {}, read: true, created_at: "2026-11-01T18:31:00Z" },
];

const ref = (index: number) => {
  const o = board.seats[index - 1]?.occupant;
  if (!o) throw new Error(`Seat ${index} is empty in the fixtures`);
  return o;
};

export const messages: MessageOut[] = [
  { id: "m1", seq: 41, client_message_id: null, sender: ref(1), body: "Good morning everyone! Welcome to our two newest members 👋", state: "visible", created_at: "2026-11-17T08:02:00Z", edited_at: null },
  { id: "m2", seq: 42, client_message_id: null, sender: ref(12), body: "Thank you, happy to be here.", state: "visible", created_at: "2026-11-17T08:10:00Z", edited_at: null },
  { id: "m3", seq: 43, client_message_id: null, sender: ref(2), body: "Reminder: the community call is on Thursday at 18:00.", state: "visible", created_at: "2026-11-17T09:31:00Z", edited_at: "2026-11-17T09:33:00Z" },
  { id: "m4", seq: 44, client_message_id: null, sender: ref(8), body: null, state: "deleted", created_at: "2026-11-17T11:47:00Z", edited_at: null },
  { id: "m5", seq: 45, client_message_id: null, sender: ref(5), body: "I'll share the notes after the call.", state: "visible", created_at: "2026-11-17T14:05:00Z", edited_at: null },
];

export const privacy: PrivacySettings = {
  phone: "private",
  whatsapp: "group",
  email: "private",
  country: "group",
  directory_listed: false,
};

export const adminOverview: AdminOverview = {
  accounts: { registered: 1284, verified: 1197, active: 1162, suspended: 6 },
  groups: { active_groups: 84, seats_filled: 1129, seats_total: 1260 },
  open_reports: 4,
  pending_reviews: 37,
  pending_proposals: 2,
  pending_closures: 1,
  open_support_requests: 9,
  email: { queued: 3, failed_last_24h: 1 },
  audit_chain_intact: true,
  database_ok: true,
};
