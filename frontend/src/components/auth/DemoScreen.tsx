"use client";

import { useQueryClient } from "@tanstack/react-query";
import { BellIcon, CameraIcon, MapPinIcon, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { LogoWordmark } from "@/components/brand/Logo";
import { FormAlert } from "@/components/states/FormAlert";
import { WakingNotice } from "@/components/states/WakingNotice";
import { Button } from "@/components/ui/button";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { enterDemo } from "@/lib/api/session";

const STEPS: { icon: LucideIcon; text: string }[] = [
  { icon: CameraIcon, text: "Kampüste gördüğün bir sorunu yaz ya da fotoğrafını çek." },
  { icon: MapPinIcon, text: "Yerini seç ve gönder. Türünü ve birimini yapay zekâ bulur." },
  { icon: BellIcon, text: "Bildiriminin nereye gittiğini telefonundan ve standdaki ekrandan izle." },
];

function useDemoEntry() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [error, setError] = useState<Error | null>(null);
  const [pending, setPending] = useState(false);

  async function enter() {
    setPending(true);
    setError(null);
    try {
      await enterDemo();
      // Onceki oturumdan kalan kullanici verisi ziyaretciye gosterilmesin
      queryClient.clear();
      router.replace("/");
    } catch (caught: unknown) {
      setError(caught instanceof Error ? caught : new Error(String(caught)));
      setPending(false);
    }
  }

  return { error, pending, enter, resume: () => router.replace("/") };
}

function Steps() {
  return (
    <ol className="space-y-4">
      {STEPS.map(({ icon: Icon, text }) => (
        <li key={text} className="flex gap-3">
          <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-primary" />
          <span>{text}</span>
        </li>
      ))}
    </ol>
  );
}

// Afisteki QR bu ekrani acar. Hesap sayfa acilinca degil dugmeye basinca olusur: QR on izlemeleri hesap
// acmasin, cihazda acik bir oturum varsa sorulmadan kapanmasin. Oturum sorgusu uyuyan sunucuyu da uyandirir.
export function DemoScreen() {
  const { data: user } = useCurrentUser();
  const { error, pending, enter, resume } = useDemoEntry();

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col justify-center gap-6 px-6 py-8">
      <LogoWordmark size="lg" />
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold">Kendin dene</h1>
        <p className="text-muted-foreground">Üyelik ve şifre yok. Kampüsteki herkes deneyebilir; sana özel bir demo hesabı açılır.</p>
      </div>
      <Steps />
      <FormAlert error={error} />
      <div className="space-y-3">
        {user && (
          <Button className="h-12 w-full text-base" onClick={resume} disabled={pending}>
            {user.full_name} olarak devam et
          </Button>
        )}
        <Button
          className="h-12 w-full text-base"
          variant={user ? "outline" : "default"}
          onClick={enter}
          disabled={pending}
        >
          {user ? "Yeni demo hesabıyla başla" : "Demo hesabıyla başla"}
        </Button>
        {pending && <WakingNotice />}
      </div>
      <p className="text-[13px] text-muted-foreground">
        Bu bir deneme ortamıdır; gönderdiklerin gerçek birimlere iletilmez ve stand ekranında görünebilir. Kişisel
        bilgi yazma, insanların yüzünü çekme.
      </p>
    </main>
  );
}
