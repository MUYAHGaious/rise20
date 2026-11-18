import type { Metadata } from "next";
import { ActionForm, REASON } from "@/components/admin/ActionForm";
import { ConfigEditor } from "@/components/admin/ConfigEditor";
import { AdminHeader, Panel, Pill, when } from "@/components/admin/ui";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Settings" };

export default async function SettingsPage() {
  const { api } = await requireAdmin();
  const [{ data: config }, { data: types }] = await Promise.all([api.GET("/api/v1/admin/config"), api.GET("/api/v1/admin/review-types")]);
  return (
    <>
      <AdminHeader title="Settings" intro="Sign-up rules, invitation links, the names shown in the app and the kinds of status review. Every change is recorded in the audit log." />
      <div className="grid gap-4 lg:grid-cols-2">
        {(config?.items ?? []).map((c) => (
          <Panel key={c.key}>
            <ConfigEditor configKey={c.key} value={c.value} />
            <p className="mt-3 text-xs text-muted">
              Last changed {when(c.updated_at)}
              {c.updated_by ? ` by ${c.updated_by.display_name}` : ""}
            </p>
          </Panel>
        ))}
      </div>

      <h2 className="mt-8 mb-3 font-display text-xl font-semibold tracking-tight">Status review types</h2>
      <p className="mb-4 max-w-prose text-muted">What a reviewer confirms when they confirm a seat. Each type names a non-financial event, such as a welcome or a profile check.</p>
      <div className="grid gap-4 lg:grid-cols-2">
        {(types?.items ?? []).map((t) => (
          <Panel key={t.code}>
            <div className="mb-3 flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold">{t.name}</p>
                <p className="font-mono text-xs text-muted">{t.code}</p>
              </div>
              <Pill tone={t.active ? "good" : "neutral"}>{t.active ? "In use" : "Retired"}</Pill>
            </div>
            <ActionForm
              method="PATCH"
              path={`/api/v1/admin/review-types/${encodeURIComponent(t.code)}`}
              fields={[
                { name: "name", label: "Name", type: "text", defaultValue: t.name, required: true },
                { name: "description", label: "Description", type: "text", defaultValue: t.description, required: true },
                { name: "active", label: "In use", type: "checkbox", defaultValue: t.active },
                REASON,
              ]}
              submitLabel="Save"
              done="Saved."
            />
          </Panel>
        ))}
        <Panel title="New review type">
          <ActionForm
            path="/api/v1/admin/review-types"
            fields={[
              { name: "code", label: "Code", type: "text", required: true, placeholder: "for example orientation_done", hint: "Lowercase letters, numbers and underscores. Can’t be changed later." },
              { name: "name", label: "Name", type: "text", required: true },
              { name: "description", label: "Description", type: "text", required: true },
              REASON,
            ]}
            submitLabel="Add review type"
            done="Added."
          />
        </Panel>
      </div>
    </>
  );
}
