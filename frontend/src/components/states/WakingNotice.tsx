"use client";

import { useEffect, useState } from "react";

// Uyanik sunucu 1-2 sn'de cevap verir; bundan uzun bekleme ucretsiz sunucunun uyandigini gosterir (30-90 sn)
const SLOW_AFTER_MS = 4_000;

// Bekleme uzarsa sebebini soyler: bos "Yükleniyor…" ekrani bozuk sanilmasin
export function WakingNotice() {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <p role="status" className="text-sm text-muted-foreground">
      {slow ? "Sunucu uyanıyor; ilk açılış 1 dakikayı bulabilir. Sayfayı kapatmayın…" : "Yükleniyor…"}
    </p>
  );
}
