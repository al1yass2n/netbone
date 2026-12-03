# Extract a backbone in the browser

[Try the web demo](sample-demo.md) to compare two methods on a real network
before installing the local app.

[Start the app](launch.md), then use the built-in collaboration network to
try extraction and export without preparing a file.

1. Open **Try an example** and choose **Weighted relationships**. This example
   has four links with weights 4, 3, 2, and 1.
2. If **Review network settings** opens, confirm that `source` and `target`
   are the endpoints and `weight` contains connection strengths. Choose
   **Use this mapping**.
3. Select **Choose method** if the method picker is closed, then choose
   **Edge Weight**. If **Compute scores** is available, select it to
   finish scoring. **How it works** on the method card explains how the
   score is computed, in the words you gave for your nodes, edges and weight.

    [![The Choose a scoring method dialog listing Disparity, Doubly Stochastic, Edge Betweenness, and Edge Weight](../assets/screens/app-choose-method.png){ .docs-shot loading=lazy }](../assets/screens/app-choose-method.png){ .docs-shot-link title="Open the full-size screenshot" }

4. Under **Filter**, the filter recommended for the method is already
   selected, and the line below the switch says why it fits. Switch to
   **Keep a fraction** and set **Retained fraction** to 50%. With these
   distinct weights, the two strongest links are retained.
5. Check **Network preview**. Teal edges belong to the backbone and gray edges
   were left out. **Backbone edges** counts retained links. Node coverage
   counts nodes incident to those links, which can differ from the number of
   output nodes when the result retains isolates. Under the counts, **What
   this backbone means** says what the kept edges and nodes mean, which groups
   they form and how big each one is, with up to two notes from your data.
   It changes as you move the filter, and **Copy** copies it as text.

    [![The analysis view with Edge Weight, a retained fraction of 50%, a preview that keeps 2 of the 4 edges, and what the backbone means](../assets/screens/app-backbone-preview.png){ .docs-shot loading=lazy }](../assets/screens/app-backbone-preview.png){ .docs-shot-link title="Open the full-size screenshot" }

6. Open **Inspect & export** to read the full description, counts included,
   and to review the method statistics. **Run settings** lists the method and
   filter settings in plain words.

    [![The Inspect & export dialog with what the backbone means, and each edge with its weight, score, and whether it was kept](../assets/screens/app-inspect.png){ .docs-shot loading=lazy }](../assets/screens/app-inspect.png){ .docs-shot-link title="Open the full-size screenshot" }

7. Open **Download** to save the description as Markdown, the statistics as
   CSV, the backbone or the full network with scores as GraphML or GEXF, the
   settings as JSON, or the full experiment as a ZIP.

Use **Copy BibTeX** in the app footer to copy the Netbone citation.

Use **Save this backbone** to add the result to the current comparison list.
To see how retention sensitivity affects the result, continue with
[comparison and sweep](evaluate.md).
