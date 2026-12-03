import { describe, expect, it } from "vitest";
import { parseArena, pointKey } from "../src/lib/arenaParse";

describe("parseArena", () => {
  it("reads the lab ASCII grid", () => {
    const layout = parseArena({
      grid: ["..R#", ".0..", "a.W.", "#..."],
    });
    expect(layout.width).toBe(4);
    expect(layout.height).toBe(4);
    expect(layout.walls.has(pointKey({ x: 3, y: 0 }))).toBe(true);
    expect(layout.walls.has(pointKey({ x: 0, y: 3 }))).toBe(true);
    expect(layout.relays).toEqual([{ x: 2, y: 0 }]);
    expect(layout.wells).toEqual([{ x: 2, y: 2 }]);
    expect(layout.spawns).toEqual([
      { team: 0, unit: "STRIDER", pos: { x: 1, y: 1 } },
      { team: 0, unit: "BULWARK", pos: { x: 0, y: 2 } },
    ]);
  });

  it("reads the terrain alias and honours explicit objective arrays", () => {
    const layout = parseArena({
      terrain: ["R.....", "..W...", "......"],
      relays: [{ position: { x: 4, y: 1 } }],
      wells: [[5, 0]],
      walls: [{ x: 1, y: 2 }],
    });
    expect(layout.relays).toEqual([{ x: 4, y: 1 }]);
    expect(layout.wells).toEqual([{ x: 5, y: 0 }]);
    expect(layout.walls.has(pointKey({ x: 1, y: 2 }))).toBe(true);
  });

  it("deduplicates objectives and tolerates missing rows", () => {
    const layout = parseArena({ relays: [[1, 1], { x: 1, y: 1 }] });
    expect(layout.relays).toEqual([{ x: 1, y: 1 }]);
    expect(layout.width).toBe(20);
    expect(layout.height).toBe(20);
  });
});
