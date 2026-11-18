import type { Metadata } from "next";
import { ActionForm } from "@/components/admin/ActionForm";
import { AdminHeader, Empty, Panel, Pill, Table, when } from "@/components/admin/ui";
import { requireAdmin } from "@/lib/api/server";

export const metadata: Metadata = { title: "Announcements" };

export default async function AdminAnnouncementsPage() {
  const { api } = await requireAdmin();
  const { data } = await api.GET("/api/v1/admin/announcements");
  const items = data?.items ?? [];
  const deliveries = await Promise.all(
    items
      .filter((a) => a.send_email)
      .map((a) => api.GET("/api/v1/admin/announcements/{announcement_id}/deliveries", { params: { path: { announcement_id: a.id } } }).then((r) => r.data)),
  );
  const counts = new Map(deliveries.filter((d) => d !== undefined).map((d) => [d.announcement_id, d.counts]));
  return (
    <>
      <AdminHeader title="Announcements" intro="Posts shown to every member on the Community page. You can also send them by email." />
      <div className="grid gap-4 lg:grid-cols-[1fr_22rem]">
        <Panel title="Published">
          {items.length > 0 ? (
            <Table label="Announcements" head={["Title", "By", "Published", "Email"]}>
              {items.map((a) => {
                const c = counts.get(a.id);
                return (
                  <tr key={a.id}>
                    <td className="font-semibold">{a.title}</td>
                    <td>{a.created_by.display_name}</td>
                    <td className="whitespace-nowrap text-muted">{a.published_at ? when(a.published_at) : <Pill tone="warn">Draft</Pill>}</td>
                    <td className="text-muted">
                      {a.send_email
                        ? c
                          ? Object.entries(c)
                              .map(([k, v]) => `${v} ${k}`)
                              .join(", ") || "Queued"
                          : "Queued"
                        : "No"}
                    </td>
                  </tr>
                );
              })}
            </Table>
          ) : (
            <Empty>No announcements yet.</Empty>
          )}
        </Panel>
        <Panel title="New announcement">
          <ActionForm
            path="/api/v1/admin/announcements"
            fields={[
              { name: "title", label: "Title", type: "text", required: true },
              { name: "body", label: "Message", type: "textarea", required: true },
              { name: "send_email", label: "Also send by email", type: "checkbox" },
              { name: "publish", label: "Publish now", type: "checkbox", defaultValue: true },
            ]}
            submitLabel="Post announcement"
            done="Posted."
          />
        </Panel>
      </div>
    </>
  );
}
