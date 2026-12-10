(() => {
  "use strict";
  const search = document.getElementById("version-search");
  const architecture = document.getElementById("architecture-filter");
  const notesFilter = document.getElementById("notes-filter");
  const pageSize = document.getElementById("page-size");
  const rows = [...document.querySelectorAll(".version-row")];
  const count = document.getElementById("result-count");
  const empty = document.getElementById("empty-state");
  const previous = document.getElementById("previous-page");
  const next = document.getElementById("next-page");
  let page = 1;

  function matches() {
    const query = search.value.trim().toLowerCase();
    return rows.filter(row => row.dataset.version.toLowerCase().includes(query)
      && (architecture.value === "all" || row.dataset[architecture.value] === "true")
      && (notesFilter.value === "all" || row.dataset.notes === notesFilter.value));
  }

  function render() {
    const filtered = matches();
    const size = Number(pageSize.value);
    const totalPages = Math.max(1, Math.ceil(filtered.length / size));
    page = Math.min(page, totalPages);
    const visible = new Set(filtered.slice((page - 1) * size, page * size));
    rows.forEach(row => {
      row.hidden = !visible.has(row);
      const button = row.querySelector(".notes-toggle");
      document.getElementById(button.getAttribute("aria-controls")).hidden = row.hidden || button.getAttribute("aria-expanded") !== "true";
    });
    empty.hidden = filtered.length !== 0;
    count.textContent = `共 ${filtered.length} 个版本${filtered.length !== rows.length ? ` / 已收录 ${rows.length} 个` : ""}`;
    document.getElementById("page-position").textContent = `${page} / ${totalPages}`;
    previous.disabled = page === 1;
    next.disabled = page === totalPages;
  }

  function filter() { page = 1; render(); }
  function reset() { search.value = ""; architecture.value = "all"; notesFilter.value = "all"; filter(); }
  function toggle(button, forceOpen = false) {
    const expanded = forceOpen || button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(expanded));
    document.getElementById(button.getAttribute("aria-controls")).hidden = !expanded;
  }

  function openHash() {
    const target = window.location.hash;
    if (target === "#scan-record") document.getElementById("scan-record").open = true;
    document.querySelectorAll("[data-section]").forEach(link => {
      const active = link.dataset.section === (target === "#scan-record" ? "scan-record" : "catalog");
      link.classList.toggle("active", active);
      if (active) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
    });
    if (!/^#v\d+-\d+-\d+$/.test(target)) return;
    const row = document.getElementById(target.slice(1));
    if (!row || !rows.includes(row)) return;
    if (!matches().includes(row)) reset();
    page = Math.floor(matches().indexOf(row) / Number(pageSize.value)) + 1;
    render();
    toggle(row.querySelector(".notes-toggle"), true);
    row.scrollIntoView({ block: "start", behavior: "auto" });
  }

  search.addEventListener("input", filter);
  architecture.addEventListener("change", filter);
  notesFilter.addEventListener("change", filter);
  pageSize.addEventListener("change", filter);
  previous.addEventListener("click", () => { page -= 1; render(); });
  next.addEventListener("click", () => { page += 1; render(); });
  document.querySelectorAll(".notes-toggle").forEach(button => button.addEventListener("click", () => toggle(button)));
  document.getElementById("reset-filters").addEventListener("click", reset);
  document.getElementById("clear-filters").addEventListener("click", () => { reset(); search.focus(); });
  window.addEventListener("hashchange", openHash);

  const themeSelect = document.getElementById("theme-select");
  const preference = window.matchMedia("(prefers-color-scheme: dark)");
  let theme = "system";
  try { theme = localStorage.getItem("shadowbot-theme") || "system"; } catch (_) { /* Optional storage. */ }
  if (!["system", "light", "dark"].includes(theme)) theme = "system";
  themeSelect.value = theme;
  function applyTheme() {
    document.body.dataset.theme = theme === "system" ? (preference.matches ? "dark" : "light") : theme;
  }
  themeSelect.addEventListener("change", () => {
    theme = themeSelect.value;
    try { localStorage.setItem("shadowbot-theme", theme); } catch (_) { /* Optional storage. */ }
    applyTheme();
  });
  preference.addEventListener("change", applyTheme);
  applyTheme();

  const navigation = document.getElementById("sidebar");
  const navButton = document.getElementById("navigation-toggle");
  const shade = document.getElementById("navigation-shade");
  function setNavigation(open) {
    navigation.classList.toggle("is-open", open);
    navButton.setAttribute("aria-expanded", String(open));
    navButton.setAttribute("aria-label", open ? "收起导航" : "展开导航");
    shade.hidden = !open;
  }
  navButton.addEventListener("click", () => setNavigation(navButton.getAttribute("aria-expanded") !== "true"));
  shade.addEventListener("click", () => setNavigation(false));
  navigation.querySelectorAll("a").forEach(link => link.addEventListener("click", () => setNavigation(false)));
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && navButton.getAttribute("aria-expanded") === "true") { setNavigation(false); navButton.focus(); }
  });
  render();
  openHash();
})();
