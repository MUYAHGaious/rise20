"use client";

import { useRouter } from "next/navigation";
import { api } from "@/lib/api/client";
import { buttonSecondary } from "@/components/ui/layout";

export function MarkAllRead() {
  const router = useRouter();
  return (
    <button
      type="button"
      className={buttonSecondary}
      onClick={async () => {
        await api.POST("/api/v1/notifications/read-all");
        router.refresh();
      }}
    >
      Mark all as read
    </button>
  );
}
