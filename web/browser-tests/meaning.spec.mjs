import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { download } from "./downloads.mjs";

// Five characters meet only the hub, so Disparity's default leaf policy keeps their edges without a test.
const csv = "source,target,weight\nhub,a,1\nhub,b,1\nhub,c,1\nhub,d,1\nhub,e,1\nhub,f,2\nf,g,3\ng,h,2\nh,f,2\n";

async function openNetwork(page) {
  await page.goto("/");
  await page.locator('input[type="file"]').setInputFiles({ name: "characters.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });
  const mapping = page.getByRole("dialog", { name: /Review network settings/ });
  await mapping.getByRole("radio", { name: /^Strength/ }).check();
  await mapping.getByText("Describe this network").click();
  await mapping.getByLabel("Nodes represent").fill("characters");
  await mapping.getByLabel("Edges represent").fill("co-appearances");
  await mapping.getByLabel("Weight represents").fill("shared chapters");
  await mapping.getByRole("button", { name: "Use this mapping" }).click();
  return page.getByRole("dialog", { name: "Choose a scoring method" });
}

test("the backbone is described in the user's words, and a note's suggestion can be tried", async ({ page }) => {
  const methods = await openNetwork(page);
  await methods.getByRole("button", { name: /^Disparity / }).click();

  // How it works explains the score once, in the user's words.
  await page.getByText("How it works", { exact: true }).click();
  await expect(page.locator(".method-how")).toContainText("co-appearances");
  await expect(page.locator(".filter-description")).toContainText("Recommended. The scores are p-values");

  const meaning = page.getByRole("region", { name: "What this backbone means" });
  await expect(meaning).toContainText("Kept co-appearances carry an unusually large share of the shared chapters");
  await expect(meaning).toContainText("The leaf policy keeps them without a test.");
  await expect(meaning.getByRole("button", { name: "Copy" })).toBeVisible();
  await meaning.getByRole("button", { name: 'Try "ignore"' }).click();
  await expect(meaning).toContainText("With the leaf policy set to ignore, the other end decides alone");
  await expect(meaning.getByRole("button", { name: 'Try "ignore"' })).toHaveCount(0);

  await page.getByRole("button", { name: "Inspect & export" }).click();
  const inspect = page.getByRole("dialog", { name: "Inspect & export" });
  const text = inspect.getByRole("region", { name: "What this backbone means" });
  await expect(text).toContainText(/Kept\. \d+ of 9 co-appearances/);
  await expect(text.getByRole("button", { name: "Copy text" })).toBeVisible();
  const file = await download(page, inspect, "Description (Markdown)");
  expect(file.suggestedFilename()).toBe("netbone-disparity-description.md");
  const markdown = await readFile(await file.path(), "utf8");
  expect(markdown).toMatch(/^# What this backbone means\n\n- \*\*Kept:\*\* \d+ of 9 co-appearances/);
});

test("a 0/1 method hides Keep a fraction and says why", async ({ page }) => {
  const methods = await openNetwork(page);
  await methods.getByRole("button", { name: /^Maximum Spanning Forest / }).click();
  const filters = page.getByRole("radiogroup", { name: "Filter" });
  await expect(filters.getByRole("radio", { name: "Method default" })).toBeChecked();
  await expect(filters.getByRole("radio", { name: "Keep a fraction" })).toHaveCount(0);
  await expect(page.locator(".filter-hidden-note")).toHaveText(
    "Keep a fraction is not offered here. Every score is 0 or 1, so a fraction keeps either the marked co-appearances or all of them.",
  );
  await expect(page.getByRole("region", { name: "What this backbone means" })).toContainText("One group of 9 characters");
});
