"use client";

import { ImageIcon, VideoIcon, XIcon } from "lucide-react";
import { useEffect, useState } from "react";

import { isVideo } from "@/lib/report";

interface FileThumbsProps {
  files: File[];
  onRemove: (index: number) => void;
}

// Fotografin onizlemesi (data: adresi). Okuma bitmeden kart kalkarsa sonuc yazilmaz
function usePreviewUrl(file: File): string | null {
  const [preview, setPreview] = useState<{ file: File; url: string } | null>(null);
  useEffect(() => {
    if (isVideo(file)) {
      return undefined;
    }
    let live = true;
    const reader = new FileReader();
    reader.onload = () => {
      if (live && typeof reader.result === "string") {
        setPreview({ file, url: reader.result });
      }
    };
    reader.readAsDataURL(file);
    return () => {
      live = false;
    };
  }, [file]);
  // Dosya degistiyse eski onizleme gosterilmez
  return preview?.file === file ? preview.url : null;
}

// Eklenen dosya: fotografin kendisi (video ve onizleme yoksa simge) + kaldir butonu. Gorunen daire 20 px, dokunma alani 44 px (UI_GUIDE bolum 8)
function FileThumb({ file, onRemove }: { file: File; onRemove: () => void }) {
  const Icon = isVideo(file) ? VideoIcon : ImageIcon;
  const preview = usePreviewUrl(file);
  return (
    <li aria-label={file.name} className="relative grid size-18 place-items-center rounded-lg border bg-muted">
      {preview ? (
        // absolute: dikey fotograf kartin satirini buyutup alttaki yazinin ustune tasmasin
        // eslint-disable-next-line @next/next/no-img-element -- cihazdaki dosya; Next Image optimize edemez
        <img src={preview} alt={`${file.name} önizleme`} className="absolute inset-0 size-full rounded-lg object-cover" />
      ) : (
        <Icon aria-hidden className="size-6 text-muted-foreground" />
      )}
      <button
        type="button"
        aria-label={`${file.name} dosyasını kaldır`}
        onClick={onRemove}
        className="absolute -top-3 -right-3 grid size-11 place-items-center rounded-full outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <span className="grid size-5 place-items-center rounded-full bg-foreground text-background">
          <XIcon aria-hidden className="size-3" />
        </span>
      </button>
    </li>
  );
}

// Secilen dosyalarin listesi; bildirim formu ve personelin kanit fotograflari ayni gorunumu kullanir
export function FileThumbs({ files, onRemove }: FileThumbsProps) {
  if (files.length === 0) {
    return null;
  }
  return (
    <ul aria-label="Eklenen dosyalar" className="flex flex-wrap gap-3 pt-2">
      {files.map((file, index) => (
        <FileThumb key={`${index}-${file.name}`} file={file} onRemove={() => onRemove(index)} />
      ))}
    </ul>
  );
}
