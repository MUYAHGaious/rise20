import type { SeatView } from "@/lib/api/types";
import { STATUS_LABEL } from "@/lib/board";
import { SeatCircle } from "./SeatCircle";

const SAMPLES: SeatView["status"][] = ["confirmed", "pending", "declined", "open"];

function sample(status: SeatView["status"]): SeatView {
  return {
    index: 8,
    role: "spark",
    branch: "left",
    tier: 3,
    position: 1,
    of: 4,
    status,
    occupant: status === "open" ? null : { member_id: "key", display_name: "Key", initials: "AB" },
    review: null,
    accessible_label: "",
  };
}

export function BoardLegend() {
  return (
    <div className="mt-5">
      <h3 className="sr-only">Status key</h3>
      <ul className="flex flex-wrap gap-x-5 gap-y-3 text-sm text-muted">
        {SAMPLES.map((status) => (
          <li key={status} className="flex items-center gap-2">
            <span className="origin-left scale-[0.6]" aria-hidden="true">
              <SeatCircle seat={sample(status)} />
            </span>
            <span className="-ml-5">{STATUS_LABEL[status]}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
