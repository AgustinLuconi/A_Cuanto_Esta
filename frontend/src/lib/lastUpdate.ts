const TZ = "America/Argentina/Buenos_Aires";
const dayKey = (d: Date) => d.toLocaleDateString("en-CA", { timeZone: TZ });

/** "Precios actualizados hoy / ayer / el 24/12", según el último precio guardado. */
export function lastUpdateLabel(iso: string, now = new Date()): string {
  const date = new Date(iso);
  if (dayKey(date) === dayKey(now)) return "Precios actualizados hoy";
  if (dayKey(date) === dayKey(new Date(now.getTime() - 86_400_000))) return "Precios actualizados ayer";
  return `Precios actualizados el ${date.toLocaleDateString("es-AR", { timeZone: TZ, day: "numeric", month: "numeric" })}`;
}
