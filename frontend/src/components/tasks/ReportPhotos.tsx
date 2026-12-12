"use client";

import { ReportPhotoList } from "@/components/cases/ReporterPhotos";
import { useReportFiles } from "@/hooks/useAttachments";

// Bildirenin fotograflari gorev kartinda: gorevli sorunun yerini gitmeden gorur; yoksa bolum cikmaz
export function ReportPhotos({ caseId }: { caseId: number }) {
  const files = useReportFiles(caseId);
  if (files.isError) {
    return <p className="text-sm text-muted-foreground">Bildirim fotoğrafları yüklenemedi.</p>;
  }
  if (!files.data || files.data.length === 0) {
    return null;
  }
  return (
    <div className="space-y-1.5">
      <h3 className="text-xs text-muted-foreground">Bildirim fotoğrafları</h3>
      <ReportPhotoList files={files.data} />
    </div>
  );
}
