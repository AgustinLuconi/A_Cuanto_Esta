import { describe, expect, it } from "vitest";
import type { CurrentPrice, Supermarket } from "@/types";
import { cheapestAvailable, computeCartTotals, sortForDisplay } from "./availablePrices";

const price = (supermarket: Supermarket, value: number, extra: Partial<CurrentPrice> = {}): CurrentPrice => ({
  supermarket, price: value, was_on_sale: false, original_price: null, discount_percentage: null,
  url: null, last_updated: "2026-12-26T09:00:00Z", is_stale: false, in_stock: true, product_image_url: null, ...extra,
});

const leche = { current_prices: [
  price("la_anonima", 100, { is_stale: true }),
  price("vea", 200, { in_stock: false }),
  price("disco", 1600),
  price("coto", 1500),
] };
const arroz = { current_prices: [price("coto", 1400), price("disco", 1300)] };
const agotado = { current_prices: [price("coto", 50, { in_stock: false })] };

describe("precios vigentes", () => {
  it("un precio viejo o sin stock no gana como más barato", () => {
    expect(cheapestAvailable(leche.current_prices)?.supermarket).toBe("coto");
    expect(cheapestAvailable(agotado.current_prices)).toBeNull();
  });

  it("un precio en $0 no compite y va al final", () => {
    const prices = [price("disco", 0), price("vea", 0, { in_stock: false }), price("jumbo", 900, { in_stock: false }), price("coto", 1500)];
    expect(cheapestAvailable(prices)?.supermarket).toBe("coto");
    expect(sortForDisplay(prices).map((p) => p.supermarket)).toEqual(["coto", "jumbo", "disco", "vea"]);
  });

  it("muestra los vigentes primero", () => {
    expect(sortForDisplay(leche.current_prices).map((p) => p.supermarket)).toEqual(["coto", "disco", "la_anonima", "vea"]);
  });
});

describe("computeCartTotals", () => {
  const products = new Map([["leche", leche], ["arroz", arroz], ["agotado", agotado]]);

  it("suma cantidades solo con precios vigentes", () => {
    const totals = computeCartTotals([{ productId: "leche", qty: 2 }, { productId: "arroz", qty: 1 }], products);
    expect(totals.mixedTotal).toBe(4300);
    expect(totals.singleStore).toEqual([{ supermarket: "coto", total: 4400 }, { supermarket: "disco", total: 4500 }]);
  });

  it("deja afuera y avisa lo que no tiene precio vigente", () => {
    const totals = computeCartTotals(
      [{ productId: "arroz", qty: 1 }, { productId: "agotado", qty: 1 }, { productId: "borrado", qty: 1 }], products);
    expect(totals.mixedTotal).toBe(1300);
    expect(totals.unpricedIds).toEqual(["agotado"]);
    expect(totals.singleStore[0]).toEqual({ supermarket: "disco", total: 1300 });
  });
});
