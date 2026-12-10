(() => {
  "use strict";
  const search = document.getElementById("version-search");
  const architecture = document.getElementById("architecture-filter");
  const rows = [...document.querySelectorAll(".version-row")];
  const count = document.getElementById("result-count");
  const empty = document.getElementById("empty-state");

  function filter() {
    const query = search.value.trim().toLowerCase();
    const arch = architecture.value;
    let matches = 0;
    rows.forEach(row => {
      const visible = row.dataset.version.toLowerCase().includes(query) && (arch === "all" || row.dataset[arch] === "true");
      row.hidden = !visible;
      const button = row.querySelector(".notes-toggle");
      const details = document.getElementById(button.getAttribute("aria-controls"));
      details.hidden = !visible || button.getAttribute("aria-expanded") !== "true";
      if (visible) matches += 1;
    });
    empty.hidden = matches !== 0;
    count.textContent = query || arch !== "all" ? `找到 ${matches} / ${rows.length} 个版本` : `共 ${rows.length} 个版本`;
  }

  function toggle(button, forceOpen = false) {
    const expanded = forceOpen || button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(expanded));
    document.getElementById(button.getAttribute("aria-controls")).hidden = !expanded;
  }

  function openHash() {
    if (!/^#v\d+-\d+-\d+$/.test(window.location.hash)) return;
    const row = document.getElementById(window.location.hash.slice(1));
    if (!row || !row.classList.contains("version-row")) return;
    if (row.hidden) {
      search.value = "";
      architecture.value = "all";
      filter();
    }
    toggle(row.querySelector(".notes-toggle"), true);
    row.scrollIntoView({ block: "start", behavior: "auto" });
  }

  search.addEventListener("input", filter);
  architecture.addEventListener("change", filter);
  document.querySelectorAll(".notes-toggle").forEach(button => button.addEventListener("click", () => toggle(button)));
  document.getElementById("clear-filters").addEventListener("click", () => {
    search.value = "";
    architecture.value = "all";
    filter();
    search.focus();
  });
  window.addEventListener("hashchange", openHash);
  filter();
  openHash();
})();
