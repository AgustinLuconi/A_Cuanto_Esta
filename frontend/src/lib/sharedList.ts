import type { ShoppingListItem } from "@/lib/shoppingListContext";

/**
 * Changuito compartido: la lista completa viaja en el link, sin cuentas ni nada guardado en el
 * servidor. Va después del "#", que el navegador no envía al pedir la página.
 *
 * Formato: `<id><cantidad>` separados por punto. El UUID se escribe en base 36 con largo fijo:
 * solo letras y números, para que WhatsApp no corte el link ni lo tome como formato (_ - *).
 */
export const SHARED_PATH = "/changuito/compartido";
export const MAX_SHARED_ITEMS = 100; // tope de /products/bulk
const MAX_QTY = 999;
const ID_LENGTH = 25; // 36^25 > 2^128
const MAX_UUID = (BigInt(1) << BigInt(128)) - BigInt(1);
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function packId(uuid: string): string {
  return BigInt("0x" + uuid.replaceAll("-", "")).toString(36).padStart(ID_LENGTH, "0");
}

function unpackId(packed: string): string | null {
  let n = BigInt(0);
  for (const char of packed) n = n * BigInt(36) + BigInt(parseInt(char, 36));
  if (n > MAX_UUID) return null;
  const hex = n.toString(16).padStart(32, "0");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

export function encodeList(items: ShoppingListItem[]): string {
  return items
    .filter((i) => UUID.test(i.productId) && i.qty >= 1)
    .slice(0, MAX_SHARED_ITEMS)
    .map((i) => packId(i.productId) + Math.min(Math.floor(i.qty), MAX_QTY))
    .join(".");
}

/** Lee una lista de un link. Ignora lo que no entiende: el link lo pudo cortar o editar cualquiera. */
export function decodeList(encoded: string): ShoppingListItem[] {
  const quantities = new Map<string, number>();
  for (const part of encoded.split(".")) {
    const match = /^([0-9a-z]{25})([1-9]\d{0,2})$/.exec(part);
    const productId = match && unpackId(match[1]!);
    if (!productId || quantities.has(productId)) continue;
    quantities.set(productId, Number(match![2]));
    if (quantities.size === MAX_SHARED_ITEMS) break;
  }
  return Array.from(quantities, ([productId, qty]) => ({ productId, qty }));
}

export function sharedListUrl(origin: string, items: ShoppingListItem[]): string {
  return `${origin}${SHARED_PATH}#${encodeList(items)}`;
}

/**
 * Suma una lista recibida a la propia. Si un producto ya está, queda la cantidad mayor y no la
 * suma: así, abrir el mismo link dos veces no duplica la compra.
 */
export function mergeLists(mine: ShoppingListItem[], received: ShoppingListItem[]): ShoppingListItem[] {
  const receivedQty = new Map(received.map((i) => [i.productId, i.qty]));
  const mineIds = new Set(mine.map((i) => i.productId));
  return [
    ...mine.map((i) => ({ ...i, qty: Math.max(i.qty, receivedQty.get(i.productId) ?? 0) })),
    ...received.filter((i) => !mineIds.has(i.productId)),
  ];
}
