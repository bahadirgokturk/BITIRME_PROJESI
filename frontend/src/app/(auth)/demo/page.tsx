import type { Metadata } from "next";

import { DemoScreen } from "@/components/auth/DemoScreen";

export const metadata: Metadata = { title: "Demo · BakırçayFlow" };

// Afisteki QR'in adresi: sifresiz demo girisi (docs/DEMO.md "QR ile demo")
export default function DemoPage() {
  return <DemoScreen />;
}
