import { describe, expect, it } from "vitest";
import { inflationVerdict, topDriver } from "./personalInflation";

const p = (product_id: string, qty: number, start_price: number, end_price: number) =>
  ({ product_id, qty, start_price, end_price, change_pct: end_price / start_price - 1 });

describe("inflationVerdict", () => {
  it("dice puntos por encima, por debajo o a la par", () => {
    expect(inflationVerdict(0.051, 0.022)).toBe("2,9 puntos por encima de la inflación general.");
    expect(inflationVerdict(-0.01, 0.022)).toBe("3,2 puntos por debajo de la inflación general.");
    expect(inflationVerdict(0.024, 0.022)).toBe("Va a la par de la inflación general.");
  });
});

describe("topDriver", () => {
  it("elige por impacto en pesos (con cantidad), no por porcentaje", () => {
    expect(topDriver([p("caramelo", 1, 100, 200), p("aceite", 3, 3000, 3300)])?.product_id).toBe("aceite");
  });
  it("si el total bajó, elige la mayor baja", () => {
    expect(topDriver([p("a", 1, 100, 150), p("b", 1, 1000, 800)])?.product_id).toBe("b");
  });
  it("no dice nada con un solo producto o sin cambios", () => {
    expect(topDriver([p("a", 1, 100, 150)])).toBeNull();
    expect(topDriver([p("a", 1, 100, 100), p("b", 1, 50, 50)])).toBeNull();
  });
});
