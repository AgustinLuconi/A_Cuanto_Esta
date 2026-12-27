"use client";

import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { getBasketInflation } from "@/lib/api";
import { inflationVerdict, topDriver } from "@/lib/personalInflation";
import { fmtPct, fmtPrice } from "@/components/design/components";
import { fmtPeriod } from "@/app/economia/format";
import type { BasketDays, BasketInflation } from "@/types";

const PERIODS: BasketDays[] = [30, 60, 90];
const MAX_ITEMS = 100; // tope del endpoint

export default function PersonalInflation({ items, nameById }: {
  items: { productId: string; qty: number }[];
  nameById: Map<string, string>;
}) {
  const [days, setDays] = useState<BasketDays>(30);
  const basket = items.slice(0, MAX_ITEMS).map((i) => ({ product_id: i.productId, qty: Math.min(i.qty, 999) }));

  const { data, isError, isPlaceholderData } = useQuery({
    queryKey: ["basketInflation", days, basket],
    queryFn: () => getBasketInflation(basket, days),
    staleTime: 10 * 60 * 1000,
    placeholderData: keepPreviousData, // al cambiar cantidades o período no parpadea
  });

  return (
    <section className="card" style={{ padding: 20 }} aria-labelledby="inflacion-personal">
      <h3 id="inflacion-personal" style={{ fontSize: 14 }}>Tu inflación personal</h3>
      <p style={{ fontSize: 12.5, color: "var(--fg-3)", margin: "4px 0 12px" }}>
        Cuánto cambió este changuito frente al dato del INDEC.
      </p>
      <div role="group" aria-label="Período" style={{ display: "flex", gap: 6, marginBottom: 16 }}>
        {PERIODS.map((p) => (
          <button key={p} className={`chip${p === days ? " active" : ""}`} aria-pressed={p === days} onClick={() => setDays(p)}>
            {p} días
          </button>
        ))}
      </div>

      <div aria-live="polite" style={{ opacity: isPlaceholderData ? 0.5 : 1, transition: "opacity .15s" }}>
        {isError ? (
          <Note>No pudimos calcularla. Probá de nuevo en un momento.</Note>
        ) : !data ? (
          <Note>Calculando…</Note>
        ) : data.change_pct == null || data.start_total == null || data.end_total == null ? (
          <Note>
            Todavía no hay historial de hace {data.period_days} días para estos productos.
            {data.period_days > 30 && " Probá con un período más corto."}
          </Note>
        ) : (
          <Result data={data} change={data.change_pct} start={data.start_total} end={data.end_total} nameById={nameById} />
        )}
      </div>
    </section>
  );
}

function Result({ data, change, start, end, nameById }: {
  data: BasketInflation;
  change: number;
  start: number;
  end: number;
  nameById: Map<string, string>;
}) {
  const { official, products, excluded_ids: excluded } = data;
  const driver = topDriver(products);
  const [first, last] = [official?.months[0], official?.months.at(-1)];
  const months = first && last ? (first === last ? fmtPeriod(first) : `${fmtPeriod(first)} a ${fmtPeriod(last)}`) : null;
  const bars = [
    { label: "Tu changuito", value: change, color: "var(--primary)", strong: true },
    ...(official ? [{ label: "INDEC general", value: official.general_pct, color: "var(--fg-4)", strong: false }] : []),
    ...(official?.food_pct != null ? [{ label: "INDEC alimentos", value: official.food_pct, color: "var(--fg-4)", strong: false }] : []),
  ];
  const max = Math.max(...bars.map((b) => Math.abs(b.value)), 0.001);

  return (
    <>
      <div className="mono" style={{ fontSize: 34, fontWeight: 700, letterSpacing: "-0.02em", lineHeight: 1.1 }}>
        {fmtPct(change)}
      </div>
      <div style={{ fontSize: 12.5, color: "var(--fg-3)", marginTop: 4 }}>
        De <span className="mono">${fmtPrice(start)}</span> a <span className="mono">${fmtPrice(end)}</span> en {data.period_days} días
      </div>
      {official && (
        <div style={{ fontSize: 13.5, fontWeight: 600, marginTop: 12 }}>{inflationVerdict(change, official.general_pct)}</div>
      )}

      <div className="col" style={{ gap: 10, margin: "14px 0" }}>
        {bars.map((b) => (
          <div key={b.label}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12.5, fontWeight: b.strong ? 600 : 400, marginBottom: 4 }}>
              <span>{b.label}</span>
              <span className="mono">{fmtPct(b.value)}</span>
            </div>
            <div style={{ height: 8, borderRadius: 4, background: "var(--bg-2)" }}>
              {/* Una baja se dibuja en verde: la barra muestra el tamaño del cambio */}
              <div style={{ height: "100%", borderRadius: 4, width: `${(Math.abs(b.value) / max) * 100}%`, background: b.value < 0 ? "var(--good)" : b.color }} />
            </div>
          </div>
        ))}
      </div>

      {months && <div style={{ fontSize: 11.5, color: "var(--fg-3)", marginBottom: 12 }}>Último dato del INDEC: {months}</div>}

      {driver && (
        <div style={{ fontSize: 12.5, color: "var(--fg-2)" }}>
          Lo que más pesó: <strong>{nameById.get(driver.product_id) ?? "un producto"}</strong> (<span className="mono">{fmtPct(driver.change_pct)}</span>)
        </div>
      )}
      {excluded.length > 0 && (
        <Note>
          Calculada con {products.length} de {products.length + excluded.length} productos: los demás no tienen precios comparables en ese período.
        </Note>
      )}
      <details style={{ fontSize: 12, color: "var(--fg-3)", marginTop: 12 }}>
        <summary style={{ cursor: "pointer" }}>Cómo se calcula</summary>
        <p style={{ margin: "8px 0 0", lineHeight: 1.5 }}>
          Tomamos los mismos productos y cantidades, cada uno en su súper más barato de cada momento, entre los que tienen precio
          en las dos fechas. Por eso puede no coincidir con el total de arriba.
          {months && (
            <> El dato del INDEC es de {months}, lo último
            publicado: no son exactamente los mismos días que los de tu changuito.</>
          )}
        </p>
      </details>
    </>
  );
}

function Note({ children }: { children: React.ReactNode }) {
  return <p style={{ fontSize: 12.5, color: "var(--fg-3)", margin: "8px 0 0" }}>{children}</p>;
}
