"use client";

import { useState } from "react";
import { MAX_SHARED_ITEMS, sharedListUrl } from "@/lib/sharedList";
import { fmtPrice } from "@/components/design/components";
import type { ShoppingListItem } from "@/lib/shoppingListContext";

export default function ShareList({ items, total }: { items: ShoppingListItem[]; total: number }) {
  const [copied, setCopied] = useState(false);
  const [manualUrl, setManualUrl] = useState<string | null>(null);

  const shareWhatsApp = () => {
    const count = `${items.length} producto${items.length === 1 ? "" : "s"}`;
    const price = total > 0 ? `, $${fmtPrice(total)} en total` : "";
    const text = `Te paso mi changuito (${count}${price}): ${sharedListUrl(window.location.origin, items)}`;
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener,noreferrer");
  };

  const copy = async () => {
    const url = sharedListUrl(window.location.origin, items);
    try {
      await navigator.clipboard.writeText(url);
      setManualUrl(null);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setManualUrl(url); // sin permiso para el portapapeles: se muestra para copiarlo a mano
    }
  };

  return (
    <section className="card" style={{ padding: 20 }} aria-labelledby="compartir">
      <h3 id="compartir" style={{ fontSize: 14 }}>Compartir</h3>
      <p style={{ fontSize: 12.5, color: "var(--fg-3)", margin: "4px 0 12px" }}>
        Quien abra el link ve esta lista con los precios actualizados. Si después la cambiás, mandá un link nuevo.
      </p>
      <div className="share-actions">
        <button className="btn" onClick={shareWhatsApp}>Enviar por WhatsApp</button>
        <button className="btn secondary" onClick={copy}><span aria-live="polite">{copied ? "Link copiado" : "Copiar link"}</span></button>
      </div>
      {manualUrl && (
        <label style={{ display: "block", fontSize: 12, color: "var(--fg-3)", marginTop: 12 }}>
          No pudimos copiarlo. Copialo desde acá:
          <input readOnly value={manualUrl} onFocus={(e) => e.target.select()}
            style={{ width: "100%", marginTop: 6, padding: "8px 10px", fontSize: 16, border: "1px solid var(--border)", borderRadius: 6, background: "var(--bg)", color: "var(--fg)" }} />
        </label>
      )}
      {items.length > MAX_SHARED_ITEMS && (
        <p style={{ fontSize: 12, color: "var(--fg-3)", margin: "10px 0 0" }}>El link incluye los primeros {MAX_SHARED_ITEMS} productos.</p>
      )}
    </section>
  );
}
