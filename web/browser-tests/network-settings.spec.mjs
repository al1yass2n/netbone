import { expect, test } from "@playwright/test";

async function openFile(page, name, text) {
  await page.goto("/");
  await page.locator('input[type="file"]').setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(text) });
  return page.getByRole("dialog", { name: /Review network settings/ });
}

test("the detected mapping names the column behind each role and keeps the data folded away", async ({ page }) => {
  const dialog = await openFile(page, "trips.csv", "from,to,flow\nParis,Lyon,12\nLyon,Nice,7\nNice,Paris,3\n");
  await expect(dialog.getByRole("term")).toHaveText(["Source", "Target", "Weight", "Direction"]);
  await expect(dialog.getByRole("definition")).toHaveText(["from", "to", "flow", "Undirected"]);
  await expect(dialog.getByText("Checking mapping")).toBeHidden();
  await expect(dialog.getByRole("cell", { name: "Paris" })).toHaveCount(0);

  await dialog.getByText("Source preview", { exact: true }).click();
  await expect(dialog.getByRole("cell", { name: "Paris" }).first()).toBeVisible();
});
