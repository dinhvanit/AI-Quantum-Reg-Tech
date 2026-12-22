import { test, expect } from "@playwright/test";

test("Danh mục chỉ tối ưu sau khi bấm Cập nhật đề xuất", async ({ page }) => {
  const email = process.env.DEMO_AUTH_EMAIL;
  const password = process.env.DEMO_AUTH_PASSWORD;
  if (email && password) {
    const { csrfToken } = await (await page.request.get("/api/auth/csrf")).json();
    await page.request.post("/api/auth/callback/credentials", {
      form: { csrfToken, email, password }, maxRedirects: 0,
    });
  }
  const requests: unknown[] = [];
  await page.route("**/api/data-sync/prices?*", (route) => route.fulfill({ json: { rows: [] } }));
  await page.route("**/api/portfolio/optimize", (route) => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ status: 503, json: { detail: "Dịch vụ tạm ngừng" } });
  });
  await page.goto("/portfolio");
  const submit = page.getByRole("button", { name: "Cập nhật đề xuất" });
  await expect(submit).toBeEnabled();
  await page.getByRole("button", { name: "QUBO / QAOA" }).click();
  const k = page.getByRole("slider", { name: /Số mã K/ });
  const floor = page.getByRole("slider", { name: /Sàn tỷ trọng/ });
  await k.press("ArrowRight");
  await floor.press("ArrowRight");
  await page.locator("#qubo-solver").selectOption("sa");
  // Wait past the former 300 ms debounce.
  await page.waitForTimeout(600);
  expect(requests).toHaveLength(0);
  await submit.click();
  await expect(page.getByText("Dịch vụ tạm ngừng")).toBeVisible();
  expect(requests).toHaveLength(1);
  expect(requests[0]).toMatchObject({ qubo: { cardinality: 6, min_weight: 0.03, solver: "sa" } });
  await k.press("ArrowLeft");
  await page.waitForTimeout(600);
  expect(requests).toHaveLength(1);
});
