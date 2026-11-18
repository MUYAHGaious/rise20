import { describe, expect, it } from "vitest";
import { branchTiers, legendSeat, shortName } from "./board";
import { board } from "./fixtures.test-data";

describe("shortName", () => {
  it("shortens to first name and last initial", () => {
    expect(shortName("Marie Dupont")).toBe("Marie D.");
    expect(shortName("Jean Luc Mbarga")).toBe("Jean M.");
  });
  it("keeps single names and accented initials", () => {
    expect(shortName("Cher")).toBe("Cher");
    expect(shortName("Aïcha Édou")).toBe("Aïcha É.");
  });
});

describe("board layout", () => {
  it("has exactly 15 seats: 1 Legend, 2 Guides, 4 Builders, 8 Sparks", () => {
    const roles = board.seats.map((s) => s.role);
    expect(roles.filter((r) => r === "legend")).toHaveLength(1);
    expect(roles.filter((r) => r === "guide")).toHaveLength(2);
    expect(roles.filter((r) => r === "builder")).toHaveLength(4);
    expect(roles.filter((r) => r === "spark")).toHaveLength(8);
  });

  it("groups each side under its Guide", () => {
    expect(branchTiers(board.seats, "left").map((t) => t.map((s) => s.index))).toEqual([[2], [4, 5], [8, 9, 10, 11]]);
    expect(branchTiers(board.seats, "right").map((t) => t.map((s) => s.index))).toEqual([[3], [6, 7], [12, 13, 14, 15]]);
    expect(legendSeat(board.seats).index).toBe(1);
  });

  it("never exposes a member on an open seat", () => {
    for (const seat of board.seats.filter((s) => s.status === "open")) {
      expect(seat.occupant).toBeNull();
      expect(seat.accessible_label).toMatch(/Open position$/);
    }
  });
});
