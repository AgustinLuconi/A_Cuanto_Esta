import type { CurrentPrice, ProductWithPrices, Supermarket } from "@/types";

/**
 * Un precio sirve para comparar si es fresco y hay stock (misma regla que
 * `is_available` en el backend). Los demás se muestran, pero no compiten.
 */
export const isAvailable = (p: Pick<CurrentPrice, "is_stale" | "in_stock" | "price">) => p.price > 0 && !p.is_stale && p.in_stock;

/** Precio vigente más barato, o null si no hay ninguno. */
export function cheapestAvailable(prices: CurrentPrice[]): CurrentPrice | null {
  return prices.filter(isAvailable).reduce<CurrentPrice | null>(
    (best, p) => (!best || p.price < best.price ? p : best), null);
}

/** Primero los vigentes y después el resto; dentro de cada grupo, de más barato a más caro. */
export function sortForDisplay(prices: CurrentPrice[]): CurrentPrice[] {
  // $0 = agotado sin precio informado: al final
  return [...prices].sort((a, b) =>
    Number(isAvailable(b)) - Number(isAvailable(a)) || Number(b.price > 0) - Number(a.price > 0) || a.price - b.price);
}

export interface CartTotals {
  /** Comprando cada producto en su supermercado más barato. */
  mixedTotal: number;
  /** Supermercados que tienen todos los productos con precio vigente, del más barato al más caro. */
  singleStore: { supermarket: Supermarket; total: number }[];
  /** Productos de la lista sin ningún precio vigente: no entran en los totales. */
  unpricedIds: string[];
}

export function computeCartTotals(
  items: { productId: string; qty: number }[],
  productById: Map<string, Pick<ProductWithPrices, "current_prices">>,
): CartTotals {
  let mixedTotal = 0;
  let priced = 0;
  const unpricedIds: string[] = [];
  const bySupermarket = new Map<Supermarket, { total: number; covers: number }>();

  for (const { productId, qty } of items) {
    const product = productById.get(productId);
    if (!product) continue; // ya no está en el catálogo: la página lo avisa aparte
    const cheapest = cheapestAvailable(product.current_prices);
    if (!cheapest) {
      unpricedIds.push(productId);
      continue;
    }
    priced += 1;
    mixedTotal += cheapest.price * qty;
    for (const p of product.current_prices.filter(isAvailable)) {
      const acc = bySupermarket.get(p.supermarket) ?? { total: 0, covers: 0 };
      bySupermarket.set(p.supermarket, { total: acc.total + p.price * qty, covers: acc.covers + 1 });
    }
  }

  const singleStore = Array.from(bySupermarket)
    .filter(([, t]) => t.covers === priced)
    .map(([supermarket, t]) => ({ supermarket, total: t.total }))
    .sort((a, b) => a.total - b.total);

  return { mixedTotal, singleStore, unpricedIds };
}
