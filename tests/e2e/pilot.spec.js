// The page itself, opened in a browser: the calculations have their own checks, but only this notices a page that
// does not start.
import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

let errors;
test.beforeEach(({ page }) => {
  errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
});
test.afterEach(() => expect(errors).toEqual([]));

const results = async (page) => {
  await page.locator("#calcola").click();
  await expect(page.locator("#tab-metodi tbody tr").first()).toBeVisible({ timeout: 45_000 });
};

test("the simulated pilot gives six methods and an Excel file", async ({ page }) => {
  await page.goto("./?lang=en");
  await page.locator("#esempio").click();
  await results(page);
  await expect(page.locator("#tab-metodi tbody tr")).toHaveCount(6);
  const [file] = await Promise.all([page.waitForEvent("download"), page.locator("#excel").click()]);
  expect(file.suggestedFilename()).toMatch(/\.xlsx$/);
  expect((await readFile(await file.path())).subarray(0, 2).toString()).toBe("PK");
});

test("Italian, on a phone, without sideways scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("./?lang=it");
  await page.locator("#esempio").click();
  await results(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
});
