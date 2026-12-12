/* Progressive enhancement only: the complete catalog and proof are static HTML. */
(() => {
  const box = document.querySelector("[data-filters]");
  if (box) {
    const search = document.getElementById("search");
    const engine = document.getElementById("engine");
    const count = document.getElementById("result-count");
    const empty = document.getElementById("no-results");
    const clear = document.getElementById("clear-filters");
    const cards = [...document.querySelectorAll(".case-card")];
    const descriptions = cards.map((card) => card.textContent.toLowerCase());
    const filter = () => {
      const terms = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      let shown = 0;
      cards.forEach((card, index) => {
        const matches = (!engine.value || engine.value === card.dataset.engine)
          && terms.every((term) => descriptions[index].includes(term));
        card.hidden = !matches;
        if (matches) shown += 1;
      });
      count.textContent = shown === cards.length
        ? shown + (shown === 1 ? " case" : " cases")
        : shown + " of " + cards.length + " cases";
      empty.hidden = shown !== 0;
      if (clear) clear.disabled = !search.value && !engine.value;
    };
    search.addEventListener("input", filter);
    engine.addEventListener("change", filter);
    clear?.addEventListener("click", () => {
      search.value = "";
      engine.value = "";
      search.focus();
      filter();
    });
    box.hidden = false;
    filter();
  }
  document.querySelectorAll(".observed-diff").forEach((comparison) => {
    const toggle = comparison.querySelector("[data-diff-toggle]");
    const status = comparison.querySelector("[data-diff-status]");
    const rows = [...comparison.querySelectorAll("tr[data-changed]")];
    if (!toggle || !status || !rows.length) return;
    toggle.closest("label").hidden = false;
    const update = () => {
      const only = toggle.checked;
      rows.forEach((row) => { row.hidden = only && row.dataset.changed !== "true"; });
      const visible = rows.filter((row) => !row.hidden).length;
      status.textContent = only ? "Showing " + visible + " changed " + (visible === 1 ? "field" : "fields")
        : "Showing all " + visible + " " + (visible === 1 ? "field" : "fields");
    };
    toggle.addEventListener("change", update);
    update();
  });
  const copy = document.querySelector("[data-copy]");
  if (copy && navigator.clipboard?.writeText) {
    const source = document.getElementById(copy.dataset.copy);
    const status = document.querySelector("[data-copy-status]");
    copy.hidden = false;
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(source.textContent);
        status.textContent = "Commands copied.";
        copy.textContent = "Copied";
      } catch {
        status.textContent = "Clipboard unavailable. You can select the commands manually.";
        copy.textContent = "Copy unavailable";
      }
    });
  }
})();
