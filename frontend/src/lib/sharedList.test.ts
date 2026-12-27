import { describe, expect, it } from "vitest";
import { decodeList, encodeList, mergeLists, sharedListUrl } from "./sharedList";

const A = "2155cc41-dd80-4ed0-a81a-f54d54312bfb";
const B = "00000000-0000-4000-8000-000000000001";
const C = "ffffffff-ffff-ffff-ffff-ffffffffffff";

describe("link del changuito", () => {
  it("ida y vuelta sin perder nada, con IDs en los extremos", () => {
    const items = [{ productId: A, qty: 2 }, { productId: B, qty: 1 }, { productId: C, qty: 120 }];
    expect(decodeList(encodeList(items))).toEqual(items);
  });

  it("usa solo letras, números y puntos, y no termina en punto", () => {
    expect(encodeList([{ productId: A, qty: 2 }, { productId: C, qty: 1 }])).toMatch(/^[0-9a-z.]+[0-9]$/);
  });

  it("la lista va después del #", () => {
    const url = new URL(sharedListUrl("https://ejemplo.com", [{ productId: A, qty: 2 }]));
    expect(url.pathname).toBe("/changuito/compartido");
    expect(decodeList(url.hash.slice(1))).toEqual([{ productId: A, qty: 2 }]);
  });

  it("ignora partes rotas, repetidas o fuera de rango", () => {
    const good = encodeList([{ productId: A, qty: 2 }]);
    expect(decodeList(`${good}.${good}.basura.${"z".repeat(25)}1.${good.slice(0, 25)}0.<script>`)).toEqual([{ productId: A, qty: 2 }]);
    expect(decodeList("")).toEqual([]);
  });

  it("respeta el tope de 100 productos", () => {
    const many = Array.from({ length: 130 }, (_, i) => ({ productId: B.slice(0, -3) + String(i).padStart(3, "0"), qty: 1 }));
    expect(decodeList(encodeList(many))).toHaveLength(100);
  });
});

describe("mergeLists", () => {
  it("agrega lo nuevo, deja la cantidad mayor y repetirlo no cambia nada", () => {
    const mine = [{ productId: A, qty: 1 }, { productId: B, qty: 5 }];
    const received = [{ productId: A, qty: 3 }, { productId: C, qty: 1 }, { productId: B, qty: 2 }];
    const merged = mergeLists(mine, received);
    expect(merged).toEqual([{ productId: A, qty: 3 }, { productId: B, qty: 5 }, { productId: C, qty: 1 }]);
    expect(mergeLists(merged, received)).toEqual(merged);
  });
});
