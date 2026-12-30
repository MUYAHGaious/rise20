import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ActionForm, REASON } from "@/components/admin/ActionForm";
import { AdminHeader, Panel, Pill, when } from "@/components/admin/ui";
import { isAdmin, requireStaff } from "@/lib/api/server";

export const metadata: Metadata = { title: "Member" };

const LEVELS = ["GENESIS", "IGNITE", "ASCEND", "SUMMIT", "APEX"];

export default async function MemberDetailPage(props: PageProps<"/admin/members/[id]">) {
  const { id } = await props.params;
  const { api, me } = await requireStaff();
  const { data: m } = await api.GET("/api/v1/admin/members/{member_id}", { params: { path: { member_id: id } } });
  if (!m) notFound();
  const admin = isAdmin(me.role);
  const superAdmin = me.role === "super_administrator";
  const self = m.id === me.id;
  return (
    <>
      <Link href="/admin/members" className="mb-3 inline-flex min-h-11 items-center text-sm font-semibold text-accent underline-offset-4 hover:underline">
        ← All members
      </Link>
      <AdminHeader title={m.display_name} intro={`@${m.username} · ${m.email} · ${m.country}`} action={<Pill tone={m.account_status === "active" ? "good" : m.account_status === "suspended" ? "bad" : "neutral"}>{m.account_status.replace("_", " ")}</Pill>} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Membership">
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-muted">Role</dt>
              <dd className="font-semibold">{m.role.replace("_", " ")}</dd>
            </div>
            <div>
              <dt className="text-muted">Level</dt>
              <dd className="font-semibold">{m.level?.display_name ?? "—"}</dd>
            </div>
            <div>
              <dt className="text-muted">Board</dt>
              <dd className="font-semibold">{m.group ? `${m.group.name}, seat ${m.seat_index}` : "Not seated"}</dd>
            </div>
            <div>
              <dt className="text-muted">Email confirmed</dt>
              <dd className="font-semibold">{m.email_verified ? "Yes" : "No"}</dd>
            </div>
            <div>
              <dt className="text-muted">Open reports about them</dt>
              <dd className="font-semibold">{m.open_reports_about}</dd>
            </div>
            <div>
              <dt className="text-muted">Joined</dt>
              <dd className="font-semibold">{when(m.created_at)}</dd>
            </div>
            <div>
              <dt className="text-muted">Account origin</dt>
              <dd className="font-semibold">{m.created_by_admin ? "System / Admin created" : "Self-registered"}</dd>
            </div>
          </dl>
        </Panel>

        <Panel title="History">
          {m.recent_status_events.length > 0 ? (
            <ul className="grid gap-2 text-sm">
              {m.recent_status_events.map((e, i) => (
                <li key={i} className="border-b border-line py-2">
                  <span className="font-mono text-xs">{e.event_type}</span>
                  {e.new_status ? <span> → {e.new_status}</span> : null}
                  <span className="block text-muted">
                    {e.actor?.display_name ?? "System"} · {when(e.created_at)}
                    {e.reason ? ` · ${e.reason}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">No changes recorded yet.</p>
          )}
        </Panel>

        {admin && !self && m.created_by_admin ? (
          <Panel title="Edit system / admin-created account" className="lg:col-span-2">
            <p className="mb-3 text-sm text-muted">
              Only accounts created automatically by the system or by an administrator can have their credentials or contact details edited here. Leave password, phone, or WhatsApp blank to keep the current value.
            </p>
            <ActionForm
              key={`${m.display_name}:${m.username}:${m.email}:${m.country}`}
              method="PATCH"
              path={`/api/v1/admin/members/${m.id}`}
              submitLabel="Save changes"
              done="Account credentials updated."
              fields={[
                { name: "display_name", label: "Display name", type: "text", required: true, defaultValue: m.display_name },
                { name: "username", label: "Username", type: "text", required: true, defaultValue: m.username },
                { name: "email", label: "Email", type: "email", required: true, defaultValue: m.email },
                {
                  name: "password",
                  label: "New password (optional)",
                  type: "password",
                  placeholder: "Leave blank to keep current password",
                  hint: "At least 12 characters. Signs out active sessions if changed.",
                },
                {
                  name: "country",
                  label: "Country code",
                  type: "text",
                  required: true,
                  defaultValue: m.country,
                  hint: "2-letter code, e.g. CM",
                },
                {
                  name: "phone",
                  label: "New phone (optional)",
                  type: "text",
                  placeholder: "Leave blank to keep current phone",
                  hint: "Include country code or local format for the chosen country.",
                },
                {
                  name: "whatsapp",
                  label: "New WhatsApp (optional)",
                  type: "text",
                  placeholder: "Leave blank to keep current WhatsApp",
                },
                REASON,
              ]}
            />
          </Panel>
        ) : null}

        {admin && !self && !m.email_verified ? (
          <Panel title="Confirm account">
            <p className="mb-3 text-sm text-muted">
              This person signed up but hasn’t used the link in their confirmation email. If you’ve checked who they are, you can confirm the account here so they can sign in. Their old email link will stop working.
            </p>
            <ActionForm path={`/api/v1/admin/members/${m.id}/confirm-account`} fields={[REASON]} submitLabel="Confirm account" done="Confirmed. They can sign in now." />
          </Panel>
        ) : null}

        {admin && !self && (m.account_status === "active" || m.account_status === "suspended") ? (
          <Panel title={m.account_status === "active" ? "Suspend account" : "Reactivate account"}>
            <ActionForm
              path={`/api/v1/admin/members/${m.id}/status`}
              extra={{ status: m.account_status === "active" ? "suspended" : "active" }}
              fields={[REASON]}
              submitLabel={m.account_status === "active" ? "Suspend" : "Reactivate"}
              tone={m.account_status === "active" ? "danger" : "primary"}
              done="Saved. The member has been told."
            />
          </Panel>
        ) : null}

        {admin && !self ? (
          <Panel title="Change level">
            <ActionForm
              path={`/api/v1/admin/members/${m.id}/level`}
              fields={[{ name: "level_code", label: "New level", type: "select", options: LEVELS.map((l) => ({ value: l, label: l })), defaultValue: m.level?.code }, REASON]}
              submitLabel="Change level"
              done="Level changed. The member has been told."
            />
          </Panel>
        ) : null}

        {admin && !self ? (
          <Panel title="Device appeal">
            <p className="mb-3 text-sm text-muted">
              One account is allowed per device. If someone who shares this member’s phone (for example a family member) needs their own account, release this member’s device so one more account can be created from it.
            </p>
            <ActionForm path={`/api/v1/admin/members/${m.id}/release-device`} fields={[REASON]} submitLabel="Release device" tone="quiet" done="Released. One more account can now be created from that device." />
          </Panel>
        ) : null}

        {superAdmin && !self ? (
          <Panel title="Staff access">
            <ActionForm
              path={`/api/v1/admin/members/${m.id}/role`}
              fields={[
                {
                  name: "role",
                  label: "Access",
                  type: "select",
                  defaultValue: m.role,
                  options: [
                    { value: "member", label: "Member" },
                    { value: "moderator", label: "Moderator" },
                    { value: "administrator", label: "Administrator" },
                    { value: "super_administrator", label: "Super administrator" },
                  ],
                },
                REASON,
              ]}
              submitLabel="Change access"
              done="Access changed. It applies from their next sign-in."
            />
          </Panel>
        ) : null}

        {!self && m.account_status === "active" ? (
          <Panel title="Moderation">
            <ActionForm
              path="/api/v1/admin/moderation-actions"
              extra={{ target_member_id: m.id }}
              fields={[
                {
                  name: "action",
                  label: "Action",
                  type: "select",
                  options: [
                    { value: "warn", label: "Send a warning" },
                    { value: "restrict_chat", label: "Pause chat access" },
                    { value: "reactivate", label: "Restore chat access" },
                  ],
                },
                { name: "expires_at", label: "Until (optional, for a pause)", type: "datetime-local" },
                REASON,
              ]}
              submitLabel="Apply"
              done="Done. The member has been told."
            />
          </Panel>
        ) : null}
      </div>
    </>
  );
}
