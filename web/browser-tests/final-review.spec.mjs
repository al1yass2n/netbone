import { expect, test } from "@playwright/test";

const network = "source,target,weight\na,b,5\nb,c,4\na,c,6\nc,d,1\nd,e,5\ne,f,4\nd,f,6\nf,g,2\n";

async function openNetwork(page, method) {
  await page.goto("/");
  await page.locator('input[type="file"]').setInputFiles({ name: "groups.csv", mimeType: "text/csv", buffer: Buffer.from(network) });
  const mapping = page.getByRole("dialog", { name: /Review network settings/ });
  await mapping.getByRole("radio", { name: /^Strength/ }).check();
  await mapping.getByRole("button", { name: "Use this mapping" }).click();
  await page.getByRole("dialog").getByRole("button", { name: new RegExp(`^${method} `) }).click();
}

async function openAlignment(page) {
  await openNetwork(page, "Edge Weight");
  await page.getByRole("button", { name: "Save this backbone" }).click();
  await expect(page.getByRole("button", { name: "Backbone saved" })).toBeVisible();
  await page.getByRole("button", { name: "Change method" }).click();
  await page.getByRole("dialog").getByRole("button", { name: /^Disparity / }).click();
  await page.getByRole("button", { name: "Save this backbone" }).click();
  await page.getByRole("button", { name: /^Compare 2/ }).click();
  await page.getByRole("button", { name: "Score alignment" }).click();
}

test("every example is on screen when the menu opens", async ({ page }) => {
  await page.goto("/");
  await page.getByText("Try an example", { exact: true }).click();
  for (const name of [/^Weighted relationships/, /^Unweighted relationships/, /^Temporal interactions/]) {
    await expect(page.getByRole("button", { name })).toBeInViewport({ ratio: 1 });
  }
});

test("the score alignment chart keeps readable labels and clear controls", async ({ page }) => {
  await openAlignment(page);
  const chart = page.locator(".score-alignment-figure svg.comparison-figure");
  await expect(chart).toBeVisible();
  expect((await chart.boundingBox()).width).toBeGreaterThanOrEqual(640);
  const overlap = await page.locator(".score-alignment-figure").evaluate((figure) => {
    const buttons = [...figure.querySelectorAll(".plot-controls button")].map((item) => item.getBoundingClientRect());
    const frame = figure.querySelector("svg.comparison-figure").getBoundingClientRect();
    return [...figure.querySelectorAll("svg.comparison-figure text")].some((text) => {
      const box = text.getBoundingClientRect();
      // The title above the frame only shows in a download.
      return box.bottom > frame.top && buttons.some((button) => box.left < button.right && box.right > button.left && box.top < button.bottom && box.bottom > button.top);
    });
  });
  expect(overlap).toBe(false);
  // Until someone zooms in, a swipe that starts on the chart still scrolls the page.
  await expect(chart).not.toHaveCSS("touch-action", "none");
  await page.getByRole("button", { name: "Zoom in" }).click();
  await expect(chart).toHaveCSS("touch-action", "none");
});

test("score alignment numbers line up on the right", async ({ page }) => {
  await openAlignment(page);
  await page.getByRole("button", { name: "Table", exact: true }).click();
  await expect(page.locator(".comparison-results tbody tr").first().locator("td").nth(2)).toHaveCSS("text-align", "right");
  await expect(page.locator(".comparison-results thead th").nth(2)).toHaveCSS("text-align", "right");
});

test("the sweep names its chart and table views like the compare page", async ({ page }) => {
  await openNetwork(page, "Edge Weight");
  await page.getByRole("button", { name: /^Sweep:/ }).click();
  await page.getByRole("button", { name: "Run sweep" }).click();
  const views = page.getByRole("group", { name: "Sweep chart view" });
  await expect(views.getByText("Chart", { exact: true })).toBeVisible();
  await expect(views.getByText("Table", { exact: true })).toBeVisible();
});

test("the sweep shows one table at a time", async ({ page }) => {
  await openNetwork(page, "Edge Weight");
  await page.getByRole("button", { name: /^Sweep:/ }).click();
  await page.getByRole("button", { name: "Run sweep" }).click();
  const measurements = page.getByRole("heading", { name: "Measurements", exact: true });
  await expect(measurements).toBeVisible();
  const views = page.getByRole("group", { name: "Sweep chart view" });
  await views.getByText("Table", { exact: true }).click();
  await expect(page.getByRole("table")).toHaveCount(1);
  await expect(measurements).toHaveCount(0);
  await views.getByText("Chart", { exact: true }).click();
  await expect(measurements).toBeVisible();
});
