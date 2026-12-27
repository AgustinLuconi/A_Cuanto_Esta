import type { BasketInflation } from "@/types";

/** Compara dos variaciones (fracciones) en puntos porcentuales. */
export function inflationVerdict(basket: number, official: number): string {
  // Se redondea primero cada una, para que la resta coincida con lo que se ve en pantalla.
  const points = (Math.round(basket * 1000) - Math.round(official * 1000)) / 10;
  if (Math.abs(points) < 0.5) return "Va a la par de la inflación general.";
  const text = Math.abs(points).toFixed(1).replace(".", ",");
  return `${text} puntos ${points > 0 ? "por encima" : "por debajo"} de la inflación general.`;
}

/** Producto que más movió el total en pesos, en el mismo sentido que el total. Null si no aporta información. */
export function topDriver(products: BasketInflation["products"]) {
  const impact = (p: BasketInflation["products"][number]) => (p.end_price - p.start_price) * p.qty;
  const total = products.reduce((sum, p) => sum + impact(p), 0);
  if (products.length < 2 || total === 0) return null;
  return products.reduce((best, p) => (impact(p) * Math.sign(total) > impact(best) * Math.sign(total) ? p : best));
}
