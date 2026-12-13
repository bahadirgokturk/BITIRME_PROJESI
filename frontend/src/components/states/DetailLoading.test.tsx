import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import ReporterCaseLoading from "@/app/(app)/cases/[id]/loading";
import ManagerCaseLoading from "@/app/(app)/manager/cases/[id]/loading";
import DepartmentLoading from "@/app/(app)/manager/departments/[id]/loading";
import StaffCaseLoading from "@/app/(app)/staff/cases/[id]/loading";
import StaffTaskLoading from "@/app/(app)/staff/tasks/[id]/loading";

// Canlida yavas agda karta basinca ekran 16 sn degismedi, kullanici tiklamayi kacti sandi (13.12.2026)
describe("detail pages", () => {
  it.each([
    ["reporter case", ReporterCaseLoading],
    ["manager case", ManagerCaseLoading],
    ["department", DepartmentLoading],
    ["staff case", StaffCaseLoading],
    ["staff task", StaffTaskLoading],
  ])("%s shows a skeleton right after the click", (_name, Loading) => {
    render(<Loading />);

    expect(screen.getByLabelText("Sayfa yükleniyor")).toHaveAttribute("aria-busy", "true");
  });
});
