/** Un descuento (fracción) en palabras: "30%", o "ninguno" si hoy no está más barato. */
export function discountLabel(fraction: number): string {
  const pct = Math.round(fraction * 100);
  return pct <= 0 ? "ninguno" : `${pct}%`;
}
