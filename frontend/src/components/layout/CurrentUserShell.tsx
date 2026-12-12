"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { FirstPasswordScreen } from "@/components/auth/FirstPasswordScreen";
import { PendingSync } from "@/components/report/PendingReports";
import { WakingNotice } from "@/components/states/WakingNotice";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { ApiError } from "@/lib/api/client";
import { loginHref } from "@/lib/loginReturn";
import { userDetail } from "@/lib/shell";

import { AppShell } from "./AppShell";

// Menu, giris yapan kullanicinin rolune gore cizilir; rol tahmin edilmez (KOD_KURALLARI kural 1)
export function CurrentUserShell({ children }: { children: ReactNode }) {
  const { data: user, isPending, error } = useCurrentUser();
  const router = useRouter();
  // Oturum yok ya da yenilenemedi (refresh cerezi de gecersiz): giris sayfasina
  const signedOut = error instanceof ApiError && error.status === 401;

  useEffect(() => {
    if (signedOut) {
      // QR'dan acilan form adresi giristen sonra donmek icin saklanir
      router.replace(loginHref(window.location.pathname, window.location.search));
    }
  }, [signedOut, router]);

  if (isPending || signedOut) {
    return (
      <>
        <div className="p-6">
          <WakingNotice />
        </div>
        {/* Sayfa gizli cizilir: veri istekleri kullanici bilgisini beklemeden yola cikar (ilk acilis zinciri
            kisalir). Rol bilinince sayfa kabugun icinde yeniden kurulur ve onbellekteki veriyi kullanir. */}
        {isPending ? <div hidden>{children}</div> : null}
      </>
    );
  }
  // Arka plan yenilemesi basarisiz olsa da bilinen kullanici gosterilmeye devam eder;
  // hata yalniz hic veri yokken tam ekran gosterilir
  if (!user) {
    return (
      <p role="alert" className="p-6 text-sm">
        Kullanıcı bilgisi alınamadı: {error?.message}
      </p>
    );
  }
  // Gecici parolayla giris: once kendi parolasi (docs/API.md "Auth", must_change_password)
  if (user.must_change_password) {
    return <FirstPasswordScreen />;
  }
  return (
    <AppShell role={user.role} userName={user.full_name} userDetail={userDetail(user)}>
      {/* Cevrimdisi kaydedilen bildirimler hangi sayfada olunursa olsun baglanti gelince gonderilir */}
      <PendingSync />
      {children}
    </AppShell>
  );
}
