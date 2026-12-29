import { expect, test } from "@playwright/test";

async function openFile(page, name, text) {
  await page.goto("/");
  await page.locator('input[type="file"]').setInputFiles({ name, mimeType: "text/plain", buffer: Buffer.from(text) });
  return page.getByRole("dialog", { name: /Review network settings/ });
}

test("the detected mapping shows each role above the file's own rows", async ({ page }) => {
  const dialog = await openFile(page, "trips.csv", "from,year,to,flow\nParis,2020,Lyon,12\nLyon,2021,Nice,7\nNice,2022,Paris,3\nParis,2023,Lille,5\n");
  const table = dialog.getByRole("table", { name: "First 3 rows" });
  await expect(table.getByRole("columnheader")).toHaveText([/^Source\s*from$/, /^Target\s*to$/, /^Weight\s*flow$/]);
  await expect(table.getByRole("row").nth(1).getByRole("cell")).toHaveText(["Paris", "Lyon", "12"]);
  await expect(table.getByRole("row")).toHaveCount(4);
  await expect(dialog.getByText("Undirected edge list")).toBeVisible();

  await dialog.getByRole("button", { name: "Show all 4 columns" }).click();
  await expect(table.getByRole("columnheader", { name: "year" })).toBeVisible();
});

test("a column named after its role is not written twice", async ({ page }) => {
  const dialog = await openFile(page, "plain.csv", "source,target\na,b\nb,c\n");
  await expect(dialog.getByRole("table", { name: "First 2 rows" }).getByRole("columnheader")).toHaveText([/^Source$/, /^Target$/]);
  await expect(dialog.getByText("Undirected, unweighted edge list")).toBeVisible();
});

test("the rows stay in view while the mapping is changed", async ({ page }) => {
  const dialog = await openFile(page, "trips.csv", "from,to,flow\nParis,Lyon,12\nLyon,Nice,7\nNice,Paris,3\n");
  await dialog.getByRole("button", { name: "Change mapping" }).click();
  await dialog.getByRole("combobox", { name: "Weight" }).selectOption({ label: "Unweighted" });
  const table = dialog.getByRole("table", { name: "First 3 rows" });
  await expect(table.getByRole("columnheader")).toHaveText([/^Source\s*from$/, /^Target\s*to$/]);
});
