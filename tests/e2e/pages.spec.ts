import { expect, test } from "@playwright/test";

test.describe("smoke – mọi trang render không lỗi", () => {
  for (const path of ["/tong-quan", "/company/VNM", "/company/PAN", "/company/VHM", "/stocks", "/portfolio", "/private", "/report/PAN"]) {
    test(path, async ({ page }) => {
      const errors: string[] = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(path);
      await expect(page.getByRole("link", { name: "Tổng quan" })).toBeVisible();
      expect(errors).toEqual([]);
    });
  }
});

test("Landing công khai ở / và dashboard 153 mã theo nhóm ngành ở /tong-quan", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Đánh giá tín nhiệm ESG");
  await page.goto("/tong-quan");
  await expect(page.getByText("Doanh nghiệp theo dõi")).toBeVisible();
  await expect(page.getByText("153", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Sức khoẻ tài chính theo ngành")).toBeVisible();
});

test("Cổng 1 – PAN có sự kiện OSINT đã duyệt tính vào năm 2024", async ({ page }) => {
  await page.goto("/company/PAN");
  await expect(page.getByText(/Khai sai thiếu thuế/).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Quét OSINT PAN năm 2024" })).toBeVisible();
  await page.getByRole("button", { name: "Thêm vào danh mục" }).click();
  await expect(page.getByText("Đã thêm PAN vào danh mục theo dõi")).toBeVisible();
});

test("Cổng 1 – mức độ công bố ESG theo trụ cột", async ({ page }) => {
  await page.goto("/company/MCM");
  const card = page.locator('[data-slot="card"]', { hasText: "Điểm ESG" }).first();
  await expect(card.getByText("Môi trường (E)")).toBeVisible();
  await expect(card.getByRole("img", { name: /Thực hành áp dụng: 2\/6/ })).toBeVisible();
  await expect(card.getByText("Hệ thống quản lý môi trường (ISO 14001)")).toBeVisible();
  await card.getByRole("tab", { name: "Chỉ tiêu G" }).click();
  await expect(card.getByText("Báo cáo PTBV được kiểm toán/đảm bảo độc lập")).toBeVisible();
  await expect(card.getByText("Chưa có điểm trụ cột E / S / G")).toHaveCount(0);
});

test("ticker không tồn tại → trang 404", async ({ page }) => {
  await page.goto("/company/XYZ");
  await expect(page.getByText("Không tìm thấy trang")).toBeVisible();
});

test("Danh mục – chọn năm dữ liệu, đối chiếu lợi suất thực tế năm sau", async ({ page }) => {
  await page.goto("/portfolio");
  await page.getByRole("button", { name: /Cân bằng tăng trưởng và ESG/ }).click();
  await expect(page.getByText("Lợi suất thực tế 2025")).toBeVisible();
  await page.getByRole("button", { name: "2023 → 2024" }).click();
  await expect(page.getByText("Lợi suất thực tế 2024")).toBeVisible();
  await expect(page.getByText("Kiểm tra OSINT năm 2023")).toBeVisible();
});

test.describe("Cổng 2 – Nạp dữ liệu bảo mật", () => {
  const FIX = "tests/fixtures/bctc-mau-qrt-2024";
  const XLSX = { name: "bctc.xlsx", mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", buffer: Buffer.from("x") };

  async function upload(page: import("@playwright/test").Page, file: string | typeof XLSX) {
    await page.goto("/private");
    await page.getByLabel("Chọn tệp hồ sơ").setInputFiles(file);
    const start = page.getByRole("button", { name: /^Phân tích \d* ?hồ sơ/ });
    await expect(start).toBeDisabled();
    await page.getByRole("checkbox", { name: /Tôi cam kết có quyền cung cấp/ }).click(); // không bật AI Agent
    await expect(start).toBeEnabled();
    await start.click();
  }

  test("từ chối tệp sai định dạng", async ({ page }) => {
    await page.goto("/private");
    await page.getByLabel("Chọn tệp hồ sơ").setInputFiles({ name: "virus.exe", mimeType: "application/octet-stream", buffer: Buffer.from("x") });
    await expect(page.getByText(/Định dạng \.exe không được hỗ trợ/)).toBeVisible();
  });

  test("PDF có lớp chữ: trích 9 chỉ tiêu → Z' → xoá dữ liệu", async ({ page }) => {
    await upload(page, `${FIX}.pdf`);
    await expect(page.getByText("Chỉ tiêu trích xuất từ báo cáo")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText("9/9 chỉ tiêu")).toBeVisible();
    for (const v of ["612.450.318.220", "1.457.563.223.991", "844.465.681.528", "1.986.504.117.390", "31.448.917.006"]) {
      await expect(page.getByRole("cell", { name: v, exact: true })).toBeVisible();
    }
    await expect(page.getByText("CÔNG TY CỔ PHẦN THỰC PHẨM MẪU QRT")).toBeVisible();
    await expect(page.getByText("Grey").first()).toBeVisible(); // Z' ≈ 2,52 → vùng Grey
    await expect(page.getByText("Cần kiểm tra lại")).toHaveCount(0);

    await page.getByRole("button", { name: "Kết thúc xử lý file trong phiên" }).click();
    await expect(page.getByText(/Tệp gốc đã được gỡ khỏi phiên lúc \d{2}:\d{2}:\d{2}/)).toBeVisible();
    await expect(page.getByRole("status").getByText(/bctc-mau-qrt-2024\.pdf/)).toBeVisible();
    await page.getByRole("button", { name: "Phân tích hồ sơ khác" }).click();
    await expect(page.getByText("Kéo thả hồ sơ vào đây")).toBeVisible();
  });

  test("PDF scan: OCR tiếng Việt trích đủ chỉ tiêu", async ({ page }) => {
    test.setTimeout(90_000);
    const outside: string[] = [];
    page.on("request", (r) => !r.url().startsWith("http://localhost") && !/^(data|blob):/.test(r.url()) && outside.push(r.url()));
    await upload(page, `${FIX}-scan.pdf`);
    await expect(page.getByText(/nhận dạng ký tự \(OCR\)/).first()).toBeVisible();
    await expect(page.getByText("Chỉ tiêu trích xuất từ báo cáo")).toBeVisible({ timeout: 75_000 });
    await expect(page.getByText(/OCR trang 1, 2/)).toBeVisible();
    for (const v of ["612.450.318.220", "1.457.563.223.991", "613.097.542.463", "1.986.504.117.390", "142.905.330.218"]) {
      await expect(page.getByRole("cell", { name: v, exact: true })).toBeVisible();
    }
    expect(outside, "tệp và OCR không được gọi ra ngoài").toEqual([]);
  });

  test("PDF hỏng → báo lỗi, quay về bước tải lên", async ({ page }) => {
    await upload(page, { name: "hong.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 không phải pdf") });
    await expect(page.getByText("Tệp PDF bị hỏng hoặc không hợp lệ.")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Kéo thả hồ sơ vào đây")).toBeVisible();
  });

  test("Excel chưa hỗ trợ → từ chối ngay khi chọn tệp", async ({ page }) => {
    await page.goto("/private");
    await page.getByLabel("Chọn tệp hồ sơ").setInputFiles(XLSX);
    await expect(page.getByText(/Định dạng \.xlsx không được hỗ trợ/)).toBeVisible();
  });

  test("huỷ khi đang xử lý quay về bước tải lên", async ({ page }) => {
    await upload(page, `${FIX}-scan.pdf`);
    await page.getByRole("button", { name: "Huỷ & xoá tệp" }).click();
    await expect(page.getByText("Kéo thả hồ sơ vào đây")).toBeVisible({ timeout: 5_000 });
  });
});
