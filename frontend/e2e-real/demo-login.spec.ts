import { expect, test } from "@playwright/test";

import { agentDecisions, createTestLocation, openFromMenu, reportProblem, signIn, waitForTimeline } from "./helpers";

const DESCRIPTION = "Kadınlar tuvaletinde tuvalet kağıdı bitmiş";

// Afisteki QR (docs/DEMO.md "QR ile demo"): ziyaretci sifresiz girer, bildirir; stand ekraninda mudur gorur.
// Backend DEMO_LOGIN_ENABLED=true ile acilmis olmali
test("a visitor enters from the poster without a password and the manager sees the report", async ({ page, request }) => {
  const location = await createTestLocation(request, "WC");
  await page.goto("/demo");
  await page.getByRole("button", { name: "Demo öğrenci olarak başla" }).click();

  const reported = await reportProblem(page, DESCRIPTION, location.name);
  await waitForTimeline(page, "İlgili birime yönlendirildi");
  const decisions = await agentDecisions(request, reported.id);
  expect(decisions.find((item) => item.agent_name === "classification")?.decision).toBe("TOILET_PAPER_EMPTY");

  await signIn(page, "manager");
  await openFromMenu(page, "Tüm Bildirimler");
  await page.getByRole("searchbox", { name: "Bildirim ara" }).fill(reported.number);
  await page.getByRole("link").filter({ hasText: reported.number }).click();
  await expect(page.getByRole("list", { name: "Yapay zekâ kararları" })).toBeVisible();
  await location.retire(request);
});
