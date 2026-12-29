import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiGet, apiGetBlob, apiRequest } from "@/lib/api/client";
import type { components } from "@/lib/api/types";

export type AttachmentRead = components["schemas"]["AttachmentRead"];

export const caseAttachmentsKey = (caseId: number) => ["cases", String(caseId), "attachments"];

// Personelin yukledigi kanit dosyalari (kind EVIDENCE); bildirenin fotograflari burada gosterilmez
export function useCaseEvidence(caseId: number) {
  return useQuery({
    queryKey: caseAttachmentsKey(caseId),
    queryFn: () => apiGet<AttachmentRead[]>(`/cases/${caseId}/attachments`),
    select: (items) => items.filter((item) => item.kind === "EVIDENCE"),
  });
}

// Bildirenin yukledigi dosyalar (kind REPORT): kendi bildirim detayinda ve personelin gorev kartinda
export function useReportFiles(caseId: number) {
  return useQuery({
    queryKey: caseAttachmentsKey(caseId),
    queryFn: () => apiGet<AttachmentRead[]>(`/cases/${caseId}/attachments`),
    select: (items) => items.filter((item) => item.kind === "REPORT"),
  });
}

// Dosyanin turunu (bildirim fotografi / kanit) backend yukleyenin rolunden belirler
export function uploadCaseFile(caseId: number, file: File) {
  const form = new FormData();
  form.append("file", file);
  return apiRequest<AttachmentRead>(`/cases/${caseId}/attachments`, { method: "POST", body: form });
}

// Acik bildirime sonradan dosya ekleme: bildirenin unuttugu fotograf ya da personelin is sonrasi fotografi
export function useAddCaseFiles(caseId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (files: File[]) => {
      for (const file of files) {
        await uploadCaseFile(caseId, file);
      }
      return files.length;
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: caseAttachmentsKey(caseId) }),
  });
}

// Personel yanlis yukledigi kanit fotografini is surerken kaldirir
export function useRemoveEvidence(caseId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (attachmentId: number) => apiRequest<void>(`/attachments/${attachmentId}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: caseAttachmentsKey(caseId) }),
  });
}

// Mudur detayinda bildirenin fotograflari ve personelin kanitlari birlikte gosterilir
export function useCaseAttachments(caseId: number) {
  return useQuery({
    queryKey: caseAttachmentsKey(caseId),
    queryFn: () => apiGet<AttachmentRead[]>(`/cases/${caseId}/attachments`),
  });
}

// Indirme yetki ister: <img src> dogrudan kullanilamaz, dosya Bearer ile alinip gecici adrese cevrilir
// (docs/API.md). Adres sorgu onbelleginde durdugu surece gecerlidir; sayfa kapaninca tarayici siler.
export function useAttachmentImage(attachmentId: number) {
  return useQuery({
    queryKey: ["attachments", attachmentId, "image"],
    queryFn: async () => URL.createObjectURL(await apiGetBlob(`/attachments/${attachmentId}`)),
    staleTime: Infinity,
  });
}
