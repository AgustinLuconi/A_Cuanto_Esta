import type { Metadata } from "next";
import OfertasContent from "./OfertasContent";

export const metadata: Metadata = {
  title: "Ofertas dudosas",
  description:
    "Descuentos de supermercados argentinos cuyo precio \"antes\" es más alto que todo lo que registramos en las últimas semanas.",
};

export default function OfertasPage() {
  return <OfertasContent />;
}
