import { AdminShell } from "@/components/admin/AdminShell";
import { isAdmin, requireStaff } from "@/lib/api/server";

export default async function AdminLayout({ children }: LayoutProps<"/admin">) {
  const { me } = await requireStaff();
  return (
    <AdminShell admin={isAdmin(me.role)} name={me.display_name} role={me.role}>
      {children}
    </AdminShell>
  );
}
