import { expect, it } from "vitest";
import { discountLabel } from "./discounts";

it("redondea y dice 'ninguno' cuando no hay descuento real", () => {
  expect(discountLabel(0.3)).toBe("30%");
  expect(discountLabel(0.0278)).toBe("3%");
  expect(discountLabel(0.004)).toBe("ninguno");
  expect(discountLabel(-0.125)).toBe("ninguno");
});
