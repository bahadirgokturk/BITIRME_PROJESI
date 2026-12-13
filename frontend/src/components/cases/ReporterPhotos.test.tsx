import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { apiUrl } from "@/lib/api/client";
import { createQueryClient } from "@/lib/queryClient";
import { server } from "@/mocks/node";

import { ReporterPhotos } from "./ReporterPhotos";

// jsdom'da createObjectURL yok (tum tarayicilarda var)
URL.createObjectURL = () => "blob:foto";

const CASE_ID = 101;
const ADD_LABEL = "Fotoğraf ya da video ekle";

function attachment(id: number, kind: string, mimeType = "image/jpeg") {
  return { id, case_id: CASE_ID, kind, mime_type: mimeType, url: `/api/v1/attachments/${id}` };
}

// Yuklenen dosyalar listeye eklenir: liste yuklemeden sonra yeniden istenir
function serveAttachments(items: ReturnType<typeof attachment>[]) {
  server.use(
    http.get(apiUrl(`/cases/${CASE_ID}/attachments`), () => HttpResponse.json(items)),
    http.post(apiUrl(`/cases/${CASE_ID}/attachments`), () => {
      const created = attachment(900 + items.length, "REPORT");
      items.push(created);
      return HttpResponse.json(created, { status: 201 });
    }),
    http.get(apiUrl("/attachments/:id"), () => new HttpResponse("png", { headers: { "Content-Type": "image/png" } })),
  );
}

function renderPhotos(canAdd: boolean) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <ReporterPhotos caseId={CASE_ID} canAdd={canAdd} />
    </QueryClientProvider>,
  );
  return userEvent.setup({ applyAccept: false });
}

describe("ReporterPhotos", () => {
  it("adds a photo to a case that was reported without one", async () => {
    serveAttachments([]);
    const user = renderPhotos(true);

    await user.upload(await screen.findByLabelText(ADD_LABEL), new File(["x"], "a.jpg", { type: "image/jpeg" }));

    expect(await screen.findByRole("status")).toHaveTextContent("1 dosya eklendi.");
    expect(await screen.findByRole("img", { name: "Bildirim fotoğrafı 1" })).toBeInTheDocument();
  });

  it("shows only the reporter's photos, not the staff evidence", async () => {
    serveAttachments([attachment(1, "REPORT"), attachment(2, "EVIDENCE")]);
    renderPhotos(true);

    expect(await screen.findByRole("img", { name: "Bildirim fotoğrafı 1" })).toBeInTheDocument();
    expect(screen.getAllByRole("img")).toHaveLength(1);
  });

  it("explains a file that cannot be used without sending it", async () => {
    serveAttachments([]);
    const user = renderPhotos(true);

    await user.upload(await screen.findByLabelText(ADD_LABEL), new File(["x"], "a.pdf", { type: "application/pdf" }));

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("offers no more files when the limit is reached", async () => {
    serveAttachments([1, 2, 3, 4, 5].map((id) => attachment(id, "REPORT")));
    renderPhotos(true);

    expect(await screen.findByRole("img", { name: "Bildirim fotoğrafı 5" })).toBeInTheDocument();
    expect(screen.queryByLabelText(ADD_LABEL)).not.toBeInTheDocument();
  });

  it("hides the section of a finished case without photos", async () => {
    serveAttachments([]);
    renderPhotos(false);

    expect(screen.queryByRole("heading", { name: "Fotoğraflar" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(ADD_LABEL)).not.toBeInTheDocument();
  });
});
