"use client";

import { ImagePlusIcon } from "lucide-react";
import { useState, type ChangeEvent } from "react";

import { FormAlert } from "@/components/states/FormAlert";
import { EvidencePhoto } from "@/components/tasks/EvidencePhotos";
import { useAddCaseFiles, useReportFiles } from "@/hooks/useAttachments";
import { photoList } from "@/lib/managerCase";
import { addFiles, REPORT_FILE_ACCEPT, REPORT_MAX_FILES } from "@/lib/report";

const TITLE_ID = "reporter-photos-title";
const FIELD_ID = "reporter-photos-file";
const BOX_CLASS =
  "flex h-14 cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed bg-muted/50 " +
  "text-sm font-medium text-primary-text peer-focus-visible:ring-3 peer-focus-visible:ring-ring/50";

type ReportFiles = NonNullable<ReturnType<typeof useReportFiles>["data"]>;

export function ReportPhotoList({ files }: { files: ReportFiles }) {
  const photos = photoList(files);
  if (photos.length === 0) {
    return null;
  }
  return (
    <ul className="flex flex-wrap gap-2">
      {photos.map((photo) => (
        <li key={photo.attachment.id}>
          <EvidencePhoto attachment={photo.attachment} label={photo.label} />
        </li>
      ))}
    </ul>
  );
}

function FilePicker({ pending, onChange }: { pending: boolean; onChange: (event: ChangeEvent<HTMLInputElement>) => void }) {
  return (
    <>
      <input
        id={FIELD_ID}
        type="file"
        multiple
        accept={REPORT_FILE_ACCEPT}
        onChange={onChange}
        disabled={pending}
        className="peer sr-only"
      />
      <label htmlFor={FIELD_ID} className={BOX_CLASS}>
        <ImagePlusIcon aria-hidden className="size-5" />
        {pending ? "Yükleniyor…" : "Fotoğraf ya da video ekle"}
      </label>
    </>
  );
}

// Secilen dosya hemen yuklenir; tur, boyut ve sayi kurali bildirim formuyla ayni (lib/report.ts)
function AddFileButton({ caseId, remaining }: { caseId: number; remaining: number }) {
  const add = useAddCaseFiles(caseId);
  const [problem, setProblem] = useState<string | null>(null);

  function pick(event: ChangeEvent<HTMLInputElement>) {
    const selection = addFiles([], Array.from(event.target.files ?? []), remaining);
    setProblem(selection.problem);
    if (selection.files.length > 0) {
      add.mutate(selection.files);
    }
    // Ayni dosya yeniden secilebilsin
    event.target.value = "";
  }

  return (
    <div className="space-y-2">
      {remaining > 0 ? <FilePicker pending={add.isPending} onChange={pick} /> : null}
      {problem ? (
        <p role="alert" className="text-sm font-medium text-destructive">
          {problem}
        </p>
      ) : null}
      <FormAlert error={add.error} />
      {add.isSuccess ? (
        <p role="status" className="text-sm text-muted-foreground">
          {add.data} dosya eklendi.
        </p>
      ) : null}
    </div>
  );
}

// Bildirenin kendi fotograflari; is bitmediyse unuttugu fotografi sonradan ekleyebilir
export function ReporterPhotos({ caseId, canAdd }: { caseId: number; canAdd: boolean }) {
  const files = useReportFiles(caseId);
  if (files.isError) {
    return <p className="text-sm text-muted-foreground">Fotoğraflar yüklenemedi.</p>;
  }
  if (!files.data || (files.data.length === 0 && !canAdd)) {
    return null;
  }
  return (
    <section aria-labelledby={TITLE_ID} className="space-y-3 surface p-4 md:p-6">
      <h2 id={TITLE_ID} className="text-base font-semibold">
        Fotoğraflar
      </h2>
      <ReportPhotoList files={files.data} />
      {canAdd ? <AddFileButton caseId={caseId} remaining={REPORT_MAX_FILES - files.data.length} /> : null}
    </section>
  );
}
