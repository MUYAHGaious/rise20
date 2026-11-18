import { Skeleton } from "@/components/ui/EmptyState";

/** Shown inside the app shell while a member screen loads. */
export default function Loading() {
  return (
    <div role="status" aria-label="Loading" className="grid gap-5">
      <Skeleton className="h-9 w-40" />
      <Skeleton className="h-44" />
      <div className="grid grid-cols-5 gap-2">
        {Array.from({ length: 5 }, (_, i) => (
          <Skeleton key={i} className="mx-auto size-14 rounded-full" />
        ))}
      </div>
      <Skeleton className="h-36" />
      <Skeleton className="h-52" />
    </div>
  );
}
