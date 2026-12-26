import { expect, it } from "vitest";
import { lastUpdateLabel } from "./lastUpdate";

const now = new Date("2026-12-26T15:00:00Z");

it("dice hoy, ayer o la fecha, en hora argentina", () => {
  expect(lastUpdateLabel("2026-12-26T06:30:00Z", now)).toBe("Precios actualizados hoy");
  expect(lastUpdateLabel("2026-12-26T02:00:00Z", now)).toBe("Precios actualizados ayer"); // 23 hs del 25
  expect(lastUpdateLabel("2026-12-20T15:00:00Z", now)).toBe("Precios actualizados el 20/12");
});
