import { QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { WakingNotice } from "@/components/states/WakingNotice";
import { apiUrl } from "@/lib/api/client";
import { createQueryClient } from "@/lib/queryClient";
import { server } from "@/mocks/node";

import { DemoScreen } from "./DemoScreen";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const START = { name: "Demo hesabıyla başla" };

function signedOut() {
  const unauthorized = () =>
    HttpResponse.json({ error: { code: "UNAUTHORIZED", message: "Oturum yok", details: {} } }, { status: 401 });
  server.use(http.get(apiUrl("/auth/me"), unauthorized), http.post(apiUrl("/auth/refresh"), unauthorized));
}

function renderScreen() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <DemoScreen />
    </QueryClientProvider>,
  );
}

describe("DemoScreen", () => {
  beforeEach(() => replace.mockClear());

  it("enters the app with one tap and no password", async () => {
    signedOut();
    renderScreen();

    expect(screen.queryByLabelText("Parola")).not.toBeInTheDocument();
    // Hoca geri bildirimi: QR herkese acik; ekran yalniz ogrenciye hitap etmez
    expect(screen.queryByText(/öğrenci/i)).not.toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", START));

    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
  });

  it("keeps an open session unless the visitor asks for a new account", async () => {
    renderScreen();

    await userEvent.click(await screen.findByRole("button", { name: /olarak devam et$/ }));

    expect(replace).toHaveBeenCalledWith("/");
    expect(screen.getByRole("button", { name: "Yeni demo hesabıyla başla" })).toBeInTheDocument();
  });

  it("shows the server message when the demo is closed or full", async () => {
    signedOut();
    server.use(
      http.post(apiUrl("/auth/demo"), () =>
        HttpResponse.json({ error: { code: "DEMO_LIMIT", message: "Sınır doldu", details: {} } }, { status: 429 }),
      ),
    );
    renderScreen();

    await userEvent.click(await screen.findByRole("button", START));

    expect(await screen.findByText("Sınır doldu")).toBeInTheDocument();
    expect(screen.getByRole("button", START)).toBeEnabled();
    expect(replace).not.toHaveBeenCalled();
  });

  it("blocks a second tap while the account is being created", async () => {
    signedOut();
    server.use(http.post(apiUrl("/auth/demo"), async () => {
      await delay("infinite");
      return HttpResponse.json({});
    }));
    renderScreen();

    await userEvent.click(await screen.findByRole("button", START));

    expect(screen.getByRole("button", START)).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("Yükleniyor…");
  });
});

describe("WakingNotice", () => {
  it("explains a long wait instead of an endless loading text", () => {
    vi.useFakeTimers();
    render(<WakingNotice />);
    expect(screen.getByRole("status")).toHaveTextContent("Yükleniyor…");

    act(() => vi.advanceTimersByTime(4_000));

    expect(screen.getByRole("status")).toHaveTextContent("Sunucu uyanıyor");
    vi.useRealTimers();
  });
});
