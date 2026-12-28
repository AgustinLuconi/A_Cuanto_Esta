"use client";

import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { getSuspiciousOffers, SUSPICIOUS_OFFERS_LIMIT } from "@/lib/api";
import { discountLabel } from "@/lib/discounts";
import { fmtPrice, ImagePlaceholder, SMSwatch, SM_BY_ID } from "@/components/design/components";
import type { Supermarket, SuspiciousOffer } from "@/types";

const smName = (id: Supermarket) => SM_BY_ID[id]?.name ?? id;

export default function OfertasContent() {
  const [supermarket, setSupermarket] = useState<Supermarket | null>(null);
  const { data, isError, isPlaceholderData, refetch } = useQuery({
    queryKey: ["suspiciousOffers", supermarket],
    queryFn: () => getSuspiciousOffers(supermarket),
    staleTime: 10 * 60 * 1000,
    placeholderData: keepPreviousData,
  });

  const checked = data?.supermarkets.reduce((sum, s) => sum + s.checked, 0) ?? 0;
  const suspicious = data?.supermarkets.reduce((sum, s) => sum + s.suspicious, 0) ?? 0;

  return (
    <div className="page">
      <h1 style={{ fontSize: 22 }}>Ofertas dudosas</h1>
      <p style={{ color: "var(--fg-3)", fontSize: 13.5, margin: "6px 0 20px", maxWidth: 640 }}>
        Descuentos cuyo precio &quot;antes&quot; es más alto que todo lo que le vimos a ese producto en las últimas semanas.
      </p>

      {isError && !data ? (
        <div className="card" style={{ padding: 24, textAlign: "center" }}>
          <p style={{ margin: "0 0 14px", fontSize: 13.5 }}>No pudimos cargar las ofertas.</p>
          <button className="btn" onClick={() => refetch()}>Reintentar</button>
        </div>
      ) : !data ? (
        <div role="status" style={{ color: "var(--fg-4)", padding: "24px 0" }}>Revisando ofertas…</div>
      ) : (
        <>
          {checked > 0 && (
            <>
              <p style={{ fontSize: 14, margin: "0 0 12px" }}>
                <strong>{suspicious.toLocaleString("es-AR")} de {checked.toLocaleString("es-AR")}</strong> ofertas revisadas no coinciden con el historial.
              </p>
              <div role="group" aria-label="Supermercado" style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 20 }}>
                <button className={`chip${supermarket === null ? " active" : ""}`} aria-pressed={supermarket === null} onClick={() => setSupermarket(null)}>
                  Todos
                </button>
                {data.supermarkets.map((s) => (
                  <button key={s.supermarket} className={`chip${supermarket === s.supermarket ? " active" : ""}`}
                    aria-pressed={supermarket === s.supermarket} onClick={() => setSupermarket(s.supermarket)}>
                    {smName(s.supermarket)} <span className="mono" style={{ fontSize: 11.5 }}>{s.suspicious} de {s.checked}</span>
                  </button>
                ))}
              </div>
            </>
          )}

          <div className="col" style={{ gap: 10, opacity: isPlaceholderData ? 0.5 : 1, transition: "opacity .15s" }}>
            {data.items.map((o) => <OfferRow key={`${o.product_id}-${o.supermarket}`} offer={o} days={data.lookback_days} />)}
            {data.items.length === 0 && (
              <div className="card" style={{ padding: 24, textAlign: "center", fontSize: 13.5, color: "var(--fg-3)" }}>
                {checked === 0
                  ? "Todavía no hay ofertas con historial suficiente para revisarlas."
                  : `No encontramos ofertas dudosas${supermarket ? ` en ${smName(supermarket)}` : ""}.`}
              </div>
            )}
          </div>

          {data.items.length >= SUSPICIOUS_OFFERS_LIMIT && (
            <p style={{ fontSize: 12.5, color: "var(--fg-3)", margin: "14px 0 0" }}>
              Mostramos las {SUSPICIOUS_OFFERS_LIMIT} con mayor diferencia. Elegí un supermercado para ver más.
            </p>
          )}

          <p style={{ fontSize: 12.5, color: "var(--fg-3)", margin: "14px 0 0", maxWidth: 640 }}>
            Disco, Jumbo, Vea y Átomo no informan el precio anterior en los datos que leemos: no podemos revisar sus ofertas, y que
            no aparezcan no quiere decir que estén bien.
          </p>

          <details style={{ fontSize: 12.5, color: "var(--fg-3)", marginTop: 20, maxWidth: 640 }}>
            <summary style={{ cursor: "pointer" }}>Cómo lo calculamos</summary>
            <p style={{ margin: "8px 0 0", lineHeight: 1.55 }}>
              Comparamos el precio &quot;antes&quot; que publica cada supermercado con lo más caro que registramos ahí en los últimos {data.lookback_days} días,
              con un 5% de tolerancia. Solo revisamos ofertas con precios de al menos 10 días, repartidos en 3 semanas o más. Miramos los precios
              una vez por día en la tienda online, así que puede haber otra explicación: una lista de precios que recién cambió, un precio de
              sucursal o un error nuestro. Tomalo como una señal para comparar, no como una prueba.
            </p>
          </details>
        </>
      )}
    </div>
  );
}

function OfferRow({ offer: o, days }: { offer: SuspiciousOffer; days: number }) {
  return (
    <article className="card offer-row">
      {o.image_url
        ? <img src={o.image_url} alt="" style={{ width: 56, height: 56, objectFit: "contain", borderRadius: 8, border: "1px solid var(--border)" }} />
        : <ImagePlaceholder w={56} h={56} label={o.product_name} />}
      <div style={{ minWidth: 0 }}>
        <Link href={`/producto/${o.product_id}`} style={{ fontWeight: 600, fontSize: 13.5, color: "var(--fg)", textDecoration: "none" }}>
          {o.product_name}
        </Link>
        <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap", fontSize: 12, color: "var(--fg-3)", marginTop: 3 }}>
          <SMSwatch sm={o.supermarket} size="sm" /> {smName(o.supermarket)}
          {o.also_in.length > 0 && <> · también en {o.also_in.map(smName).join(", ")}</>}
        </div>
        <div style={{ fontSize: 12.5, color: "var(--fg-2)", marginTop: 8, lineHeight: 1.5 }}>
          Dice que costaba <span className="mono">${fmtPrice(o.claimed_original_price)}</span> y ahora <span className="mono">${fmtPrice(o.price)}</span>.
          {" "}Lo más caro que lo vimos en {days} días: <span className="mono">${fmtPrice(o.real_max_price)}</span>{o.real_discount_pct < 0 && ": hoy está más caro"}.
        </div>
      </div>
      <dl className="offer-discounts">
        <div><dt>Anunciado</dt><dd className="mono">{discountLabel(o.claimed_discount_pct)}</dd></div>
        <div><dt>Real</dt><dd className="mono" style={{ color: "var(--bad)" }}>{discountLabel(o.real_discount_pct)}</dd></div>
      </dl>
    </article>
  );
}
