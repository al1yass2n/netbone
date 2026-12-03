import assert from "node:assert/strict";
import { readdirSync } from "node:fs";
import test from "node:test";
import { methodFamily, methodSource } from "../src/methodCatalog.ts";
import { fillGuideText, filterOptions, guideWords, hiddenFilters } from "../src/utils.ts";

const context = { dataset: "Les Misérables", nodes: "characters", edges: "co-appearances", weight: "shared chapters", weightSemantics: "strength", time: "" };

const fit = (recommended, works = [], notUseful = []) => Object.fromEntries([
  [recommended, { fit: "recommended", why: "Best." }],
  ...works.map((name) => [name, { fit: "works", why: "Fine." }]),
  ...notUseful.map((name) => [name, { fit: "not_useful", why: "Every score is 0 or 1, so a fraction keeps either the marked {edges} or all of them." }]),
]);

const method = (recommended, filters, output_type = "score") => ({ name: "m", output_type, recommended_filter: recommended, guide: { filters } });

test("every documented method has a family and a source label", () => {
  const names = readdirSync(new URL("../../docs/methods/", import.meta.url))
    .filter((file) => file.endsWith(".md"))
    .map((file) => file.slice(0, -3));
  assert.ok(names.length >= 20);
  for (const name of names) {
    const target = name.startsWith("node_") ? "node" : "edge";
    assert.notEqual(methodFamily({ name, target }), "Other methods", name);
    if (name !== "edge_weight") assert.ok(methodSource({ name, target }), name);
  }
});

test("guide texts take the user's words, capitalized at the start of a sentence", () => {
  assert.equal(
    fillGuideText("{Edges} carry {weight} between {nodes}; {Weight} is kept. {unknown}", context),
    "Co-appearances carry shared chapters between characters; Shared chapters is kept. {unknown}",
  );
  assert.deepEqual(guideWords({ ...context, nodes: "  ", edges: " club  ties " }), { nodes: "nodes", edges: "club ties", weight: "shared chapters" });
  // A count reads as its plural, as in "the most joint publications"; the library does the same.
  assert.equal(guideWords({ ...context, weight: "The number of  joint publications" }).weight, "joint publications");
  assert.equal(guideWords({ ...context, weight: "number of" }).weight, "number of");
});

test("the filter switch offers the filters that fit, recommended first", () => {
  // p-value methods: a method default only repeats Significance at 0.05, so it is left out.
  assert.deepEqual(filterOptions(method("significance", fit("significance", ["threshold", "fraction", "default"]), "pvalue")), ["significance", "fraction", "threshold"]);
  // 0/1 selections: a fraction keeps all marked edges or all edges, so it is hidden with its reason.
  const selection = method("default", fit("default", ["threshold"], ["fraction"]));
  assert.deepEqual(filterOptions(selection), ["default", "threshold"]);
  assert.deepEqual(hiddenFilters(selection).map(({ name }) => name), ["fraction"]);
  assert.match(fillGuideText(hiddenFilters(selection)[0].why, context), /the marked co-appearances or all of them/);
  // Rankings keep a fraction first; a cutoff can be the recommendation, as for Link Salience.
  assert.deepEqual(filterOptions(method("fraction", fit("fraction", ["threshold", "default"]))), ["fraction", "threshold"]);
  assert.deepEqual(filterOptions(method("threshold", fit("threshold", ["fraction", "default"]))), ["threshold", "fraction"]);
  assert.deepEqual(hiddenFilters(method("threshold", fit("threshold", ["fraction"]))), []);
});
