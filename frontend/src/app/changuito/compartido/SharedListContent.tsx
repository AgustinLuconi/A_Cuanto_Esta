"use client";

import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { getProductsBulk } from "@/lib/api";
import { cheapestAvailable, computeCartTotals } from "@/lib/availablePrices";
import { decodeList } from "@/lib/sharedList";
import { useShoppingList, type ShoppingListItem } from "@/lib/shoppingListContext";
import { Price, SMSwatch, SM_BY_ID, ImagePlaceholder } from "@/components/design/components";

export default function SharedListContent() {
  const router = useRouter();
  const { items: mine, mergeItems, replaceItems } = useShoppingList();
  // null mientras no se leyó el link: el "#" solo existe en el navegador.
  const [shared, setShared] = useState<ShoppingListItem[] | null>(null);

  useEffect(() => {
    const read = () => setShared(decodeList(window.location.hash.slice(1)));
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  const ids = (shared ?? []).map((i) => i.productId);
  const { data: products, isError, refetch } = useQuery({
    queryKey: ["changuitoProducts", [...ids].sort().join(",")],
    queryFn: () => getProductsBulk(ids),
    enabled: ids.length > 0,
  });

  if (shared === null) return <div className="page" style={{ color: "var(--fg-4)" }}>Cargando…</div>;

  const productById = new Map((products ?? []).map((p) => [p.id, p]));
  const found = shared.filter((i) => productById.has(i.productId));

  if (shared.length === 0 || (products && found.length === 0)) {
    return (
      <div className="page" style={{ textAlign: "center", padding: "64px 16px" }}>
        <h1 style={{ fontSize: 20, marginBottom: 8 }}>No pudimos leer esta lista</h1>
        <p style={{ color: "var(--fg-3)", marginBottom: 16, fontSize: 13.5 }}>
          Puede que el link esté cortado o que sus productos ya no estén. Pedí que te lo manden de nuevo.
        </p>
        <Link href="/" className="btn">Buscar productos</Link>
      </div>
    );
  }

  if (isError && !products) {
    return (
      <div className="page" style={{ textAlign: "center", padding: "64px 16px" }}>
        <h1 style={{ fontSize: 20, marginBottom: 8 }}>No pudimos cargar los precios</h1>
        <p style={{ color: "var(--fg-3)", marginBottom: 16, fontSize: 13.5 }}>La lista está bien. Probá de nuevo en un momento.</p>
        <button className="btn" onClick={() => refetch()}>Reintentar</button>
      </div>
    );
  }

  const { mixedTotal, unpricedIds } = computeCartTotals(found, productById);
  const missing = shared.length - found.length;
  const save = (action: (items: ShoppingListItem[]) => void) => { action(found); router.push("/changuito"); };

  return (
    <div className="page">
      <h1 style={{ fontSize: 22 }}>Te compartieron un changuito</h1>
      <p style={{ color: "var(--fg-3)", fontSize: 13.5, margin: "6px 0 20px" }}>
        {shared.length} producto{shared.length === 1 ? "" : "s"}, con los precios actualizados.
      </p>

      <div className="layout-aside">
        <div className="col" style={{ gap: 10 }}>
          {!products && <div style={{ color: "var(--fg-4)", padding: "24px 0" }}>Cargando precios…</div>}
          {found.map(({ productId, qty }) => {
            const p = productById.get(productId)!;
            const cheapest = cheapestAvailable(p.current_prices);
            return (
              <div key={productId} className="card item-row">
                {p.image_url
                  ? <img src={p.image_url} alt="" style={{ width: 56, height: 56, objectFit: "contain", borderRadius: 8, border: "1px solid var(--border)" }} />
                  : <ImagePlaceholder w={56} h={56} label={p.brand ?? p.name} />}
                <div style={{ flex: 1, minWidth: 0 }}>
                  <Link href={`/producto/${p.id}`} style={{ fontWeight: 600, fontSize: 13.5, color: "var(--fg)", textDecoration: "none" }}>
                    {p.full_name}
                  </Link>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap", fontSize: 12, color: "var(--fg-3)", marginTop: 3 }}>
                    {cheapest
                      ? <>más barato en <SMSwatch sm={cheapest.supermarket} size="sm" /> {SM_BY_ID[cheapest.supermarket]?.name ?? cheapest.supermarket}</>
                      : "Sin precio vigente · no suma al total"}
                  </div>
                </div>
                <span className="mono" style={{ fontSize: 13, color: "var(--fg-2)" }}>× {qty}</span>
                {cheapest && <Price value={cheapest.price * qty} size="md" />}
              </div>
            );
          })}
        </div>

        {products && (
          <div className="card" style={{ padding: 20 }}>
            <h2 style={{ fontSize: 14, marginBottom: 10 }}>Total de la lista</h2>
            <Price value={mixedTotal} size="xl" />
            <div style={{ fontSize: 12, color: "var(--fg-3)", margin: "6px 0 16px" }}>
              Comprando cada producto en su súper más barato.
              {unpricedIds.length > 0 && ` No incluye ${unpricedIds.length} sin precio vigente.`}
              {missing > 0 && ` ${missing} ya no ${missing === 1 ? "está" : "están"} en el catálogo.`}
            </div>
            <div className="col" style={{ gap: 8 }}>
              {mine.length === 0 ? (
                <button className="btn" style={{ justifyContent: "center" }} onClick={() => save(replaceItems)}>Guardar en mi changuito</button>
              ) : (
                <>
                  <button className="btn" style={{ justifyContent: "center" }} onClick={() => save(mergeItems)}>Sumar a mi changuito</button>
                  <button className="btn secondary" style={{ justifyContent: "center" }} onClick={() => save(replaceItems)}>Reemplazar el mío</button>
                  <p style={{ fontSize: 12, color: "var(--fg-3)", margin: "4px 0 0" }}>
                    Ya tenés {mine.length} producto{mine.length === 1 ? "" : "s"}. Si sumás, los repetidos quedan con la cantidad mayor. Si reemplazás, se borra tu lista actual.
                  </p>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
