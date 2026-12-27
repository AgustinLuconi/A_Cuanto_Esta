import type { Metadata } from "next";
import SharedListContent from "./SharedListContent";

export const metadata: Metadata = {
  title: "Te compartieron un changuito",
  description: "Mirá la lista con los precios actualizados y sumala a tu changuito.",
  openGraph: {
    title: "Te compartieron un changuito",
    description: "Mirá la lista con los precios actualizados y sumala a tu changuito.",
  },
  robots: { index: false },
};

export default function ChanguitoCompartidoPage() {
  return <SharedListContent />;
}
