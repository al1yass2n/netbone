import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { download } from "./downloads.mjs";

// Two triangles joined by one tie, so a node method keeps some nodes and drops the rest.
const network = "source,target,weight\na,b,5\nb,c,4\na,c,6\nc,d,1\nd,e,5\ne,f,4\nd,f,6\nf,g,2\n";

async function openNetwork(page, method) {
  await page.goto("/");
  await page.locator('input[type="file"]').setInputFiles({ name: "groups.csv", mimeType: "text/csv", buffer: Buffer.from(network) });
  const mapping = page.getByRole("dialog", { name: /Review network settings/ });
  await mapping.getByRole("radio", { name: /^Strength/ }).check();
  await mapping.getByRole("button", { name: "Use this mapping" }).click();
  await page.getByRole("dialog").getByRole("button", { name: new RegExp(`^${method} `) }).click();
}

/** WCAG contrast between two computed "rgb(r, g, b)" colors. */
function contrast(first, second) {
  const luminance = (color) => {
    const [r, g, b] = color.match(/[\d.]+/g).slice(0, 3).map((part) => {
      const value = Number(part) / 255;
      return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [dark, light] = [luminance(first), luminance(second)].sort((a, b) => a - b);
  return (light + 0.05) / (dark + 0.05);
}

for (const colorScheme of ["light", "dark"]) {
  test(`nodes left out of the backbone stay visible but quieter in ${colorScheme} mode`, async ({ page }) => {
    await page.emulateMedia({ colorScheme });
    await openNetwork(page, "Node Degree");
    const preview = page.getByRole("img", { name: "Backbone graph preview" });
    const excluded = preview.locator("circle.graph-node:not(.is-retained):not(.is-isolated)").first();
    const kept = preview.locator("circle.graph-node.is-retained").first();
    await expect(excluded).toBeVisible();
    await expect(kept).toBeVisible();
    const paper = await page.locator(".graph-preview").evaluate((element) => getComputedStyle(element).backgroundColor);
    const outline = await excluded.evaluate((element) => getComputedStyle(element).stroke);
    const inside = await excluded.evaluate((element) => getComputedStyle(element).fill);
    const keptFill = await kept.evaluate((element) => getComputedStyle(element).fill);
    // Graphics need 3:1 to be seen; the inside stays close to the paper so kept nodes stand out.
    expect(contrast(outline, paper)).toBeGreaterThanOrEqual(3);
    expect(contrast(inside, paper)).toBeLessThan(contrast(keptFill, paper));
    await expect(page.getByRole("group", { name: "Graph legend" })).toContainText("Excluded nodes");
  });
}

test("nodes left out of the backbone never cover its edges", async ({ page }) => {
  await openNetwork(page, "Node Degree");
  await page.getByRole("spinbutton", { name: "Retained fraction in percent" }).fill("50");
  await page.keyboard.press("Tab");
  const preview = page.getByRole("img", { name: "Backbone graph preview" });
  await expect(preview.locator(".graph-edge.is-retained").first()).toBeAttached();
  // SVG paints in document order, so the last excluded node must come before the first kept edge.
  const order = await preview.evaluate((svg) => {
    const drawn = [...svg.querySelectorAll(".graph-edge, .graph-node")];
    const isExcludedNode = (item) => item.matches(".graph-node:not(.is-retained):not(.is-isolated)");
    return { lastExcluded: drawn.findLastIndex(isExcludedNode), firstKept: drawn.findIndex((item) => item.matches(".graph-edge.is-retained")) };
  });
  expect(order.lastExcluded).toBeGreaterThanOrEqual(0);
  expect(order.lastExcluded).toBeLessThan(order.firstKept);
});

test("the sweep chart fits the window and its title is kept for the download", async ({ page }, testInfo) => {
  test.setTimeout(60_000);
  await openNetwork(page, "Edge Weight");
  await page.getByRole("button", { name: /^Sweep:/ }).click();
  await page.getByRole("button", { name: "Run sweep" }).click();
  await expect(page.getByRole("heading", { name: "Sweep results" })).toBeVisible();
  const chart = page.getByRole("group", { name: /Edge retention by/ });
  await expect(chart).toBeVisible();
  const box = await chart.boundingBox();
  if (testInfo.project.name === "desktop") {
    await page.evaluate(() => window.scrollTo(0, 0));
    expect((await chart.boundingBox()).y + box.height).toBeLessThanOrEqual(page.viewportSize().height);
  }
  // The menu above the chart already names the measurement, so the drawn title starts outside the frame.
  const heading = await chart.locator("text", { hasText: /^Edge retention by/ }).boundingBox();
  expect(heading.y + heading.height).toBeLessThanOrEqual(box.y + 1);

  const file = await download(page, page.getByRole("main"), "Chart (SVG)");
  const svg = await readFile(await file.path(), "utf8");
  const [, , top, width, height] = svg.match(/viewBox="(\S+) (\S+) (\S+) (\S+)"/).map(Number);
  expect(top).toBe(0);
  expect(svg).toContain(`width="${width}" height="${height}"`);
  expect(svg).toContain(">Edge retention by cutoff</text>");
});
