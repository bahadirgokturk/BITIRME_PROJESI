import { Skeleton } from "@/components/ui/skeleton";

// Detay sayfalarinin loading.tsx'i: adresinde [id] olan sayfa sunucudan istenir ve yavas agda saniyeler
// surer. Bu iskelet onceden indirilir, tiklayinca hemen gorunur; tiklama kacti sanilmaz.
export function DetailLoading() {
  return (
    <div aria-label="Sayfa yükleniyor" aria-busy="true" className="mx-auto w-full max-w-[720px] space-y-4">
      <Skeleton className="h-3 w-24" />
      <Skeleton className="h-8 w-2/3" />
      <Skeleton className="h-48 w-full" />
    </div>
  );
}
