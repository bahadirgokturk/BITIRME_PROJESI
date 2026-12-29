"use client";

import { useState } from "react";

import { FormAlert } from "@/components/states/FormAlert";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { useRemoveEvidence, type AttachmentRead } from "@/hooks/useAttachments";

const ACTION_CLASS = "h-11 flex-1";

// Silme geri alinamaz: telefonda yanlis dokunma icin once onay istenir
export function RemoveEvidenceDialog({ attachment, label }: { attachment: AttachmentRead; label: string }) {
  const [open, setOpen] = useState(false);
  const remove = useRemoveEvidence(attachment.case_id);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger
        render={<Button type="button" variant="outline" className="h-11 w-20 text-xs" aria-label={`${label}: kaldır`} />}
      >
        Kaldır
      </DialogTrigger>
      <DialogContent showCloseButton={false} className="gap-3 p-6">
        <DialogTitle className="text-lg font-semibold">Fotoğraf kaldırılsın mı?</DialogTitle>
        <DialogDescription>{label} silinir ve geri getirilemez.</DialogDescription>
        <FormAlert error={remove.error} />
        <div className="flex gap-2">
          <DialogClose render={<Button type="button" variant="outline" className={ACTION_CLASS} />}>Vazgeç</DialogClose>
          <Button
            type="button"
            variant="destructive"
            className={ACTION_CLASS}
            disabled={remove.isPending}
            onClick={() => remove.mutate(attachment.id, { onSuccess: () => setOpen(false) })}
          >
            {remove.isPending ? "Kaldırılıyor…" : "Kaldır"}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
