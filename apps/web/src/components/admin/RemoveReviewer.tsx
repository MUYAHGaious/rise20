"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, errorMessage } from "@/lib/api/client";

export function RemoveReviewer({ groupId, memberId, name }: { groupId: string; memberId: string; name: string }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  return (
    <span className="flex items-center gap-2">
      {error ? <span className="text-xs text-declined-text">{error}</span> : null}
      <button
        type="button"
        aria-label={`Remove ${name} as reviewer`}
        onClick={async () => {
          const { error: err } = await api.DELETE("/api/v1/admin/groups/{group_id}/reviewers/{member_id}", { params: { path: { group_id: groupId, member_id: memberId } } });
          if (err) setError(errorMessage(err));
          else router.refresh();
        }}
        className="min-h-11 rounded-full px-4 text-sm font-semibold text-declined-text hover:bg-surface"
      >
        Remove
      </button>
    </span>
  );
}
