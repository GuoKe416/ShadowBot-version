(() => {
  "use strict";
  document.documentElement.classList.add("js");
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
  const selectControls = [];

  function enhanceSelect(select) {
    const label = select.getAttribute("aria-label") || select.closest("label")?.querySelector(".sr-only")?.textContent || "选择";
    const control = document.createElement("span");
    control.className = "select-control";
    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "select-trigger";
    trigger.setAttribute("role", "combobox");
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    trigger.setAttribute("aria-label", label);
    trigger.setAttribute("aria-controls", `${select.id}-menu`);
    const value = document.createElement("span");
    value.className = "select-value";
    trigger.append(value);
    trigger.insertAdjacentHTML("beforeend", '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="m4 6 4 4 4-4" stroke-linecap="round" stroke-linejoin="round"/></svg>');
    const menu = document.createElement("span");
    menu.id = `${select.id}-menu`;
    menu.className = "select-menu";
    menu.setAttribute("role", "listbox");
    menu.setAttribute("aria-label", label);
    menu.hidden = true;
    let activeIndex = select.selectedIndex;
    let query = "";
    let lastTyped = 0;
    const options = [...select.options].map((option, index) => {
      const item = document.createElement("span");
      item.id = `${select.id}-option-${index}`;
      item.className = "select-option";
      item.setAttribute("role", "option");
      const text = document.createElement("span");
      text.textContent = option.label;
      const check = document.createElement("span");
      check.className = "select-check";
      check.setAttribute("aria-hidden", "true");
      check.textContent = "✓";
      item.append(text, check);
      item.addEventListener("click", () => choose(index));
      menu.append(item);
      return item;
    });
    control.append(trigger, menu);
    select.after(control);
    select.hidden = true;

    function sync() {
      value.textContent = select.selectedOptions[0]?.label || "";
      options.forEach((item, index) => item.setAttribute("aria-selected", String(index === select.selectedIndex)));
    }
    function activate(index) {
      activeIndex = (index + options.length) % options.length;
      options.forEach((item, i) => item.classList.toggle("is-active", i === activeIndex));
      trigger.setAttribute("aria-activedescendant", options[activeIndex].id);
    }
    function close() {
      control.classList.remove("is-open");
      menu.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
      trigger.removeAttribute("aria-activedescendant");
      query = "";
    }
    function open() {
      selectControls.forEach(other => other.close());
      menu.hidden = false;
      control.classList.add("is-open");
      control.classList.remove("align-end", "opens-up");
      trigger.setAttribute("aria-expanded", "true");
      activate(select.selectedIndex);
      const rect = menu.getBoundingClientRect();
      if (rect.right > document.documentElement.clientWidth - 12) control.classList.add("align-end");
      if (rect.bottom > window.innerHeight - 12 && trigger.getBoundingClientRect().top > rect.height + 12) control.classList.add("opens-up");
    }
    function choose(index) {
      const changed = select.selectedIndex !== index;
      select.selectedIndex = index;
      sync();
      close();
      trigger.focus({ preventScroll: true });
      if (changed) select.dispatchEvent(new Event("change", { bubbles: true }));
    }
    trigger.addEventListener("click", () => menu.hidden ? open() : close());
    trigger.addEventListener("keydown", event => {
      const isOpen = !menu.hidden;
      if (event.key === "Tab") { close(); return; }
      if (event.key === "Escape") { close(); event.preventDefault(); return; }
      if (["ArrowDown", "ArrowUp", "Home", "End", "Enter", " "].includes(event.key)) {
        event.preventDefault();
        if (!isOpen) { open(); return; }
        if (event.key === "ArrowDown") activate(activeIndex + 1);
        else if (event.key === "ArrowUp") activate(activeIndex - 1);
        else if (event.key === "Home") activate(0);
        else if (event.key === "End") activate(options.length - 1);
        else choose(activeIndex);
      } else if (event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
        event.preventDefault();
        if (!isOpen) open();
        const now = Date.now();
        query = now - lastTyped < 700 ? query + event.key.toLowerCase() : event.key.toLowerCase();
        lastTyped = now;
        const index = [...select.options].findIndex(option => option.label.toLowerCase().startsWith(query));
        if (index >= 0) activate(index);
      }
    });
    select.addEventListener("change", sync);
    sync();
    return { close, sync, control };
  }
  document.querySelectorAll("select").forEach(select => selectControls.push(enhanceSelect(select)));
  document.addEventListener("click", event => selectControls.forEach(item => {
    if (!item.control.contains(event.target)) item.close();
  }));
  document.addEventListener("focusin", event => selectControls.forEach(item => {
    if (!item.control.contains(event.target)) item.close();
  }));
  window.addEventListener("resize", () => selectControls.forEach(item => item.close()));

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
    let index = 0;
    rows.forEach(row => {
      const wasHidden = row.hidden;
      row.hidden = !visible.has(row);
      if (row.hidden) row.classList.remove("is-entering");
      else {
        row.style.setProperty("--entry-delay", `${Math.min(index, 5) * 25}ms`);
        if (wasHidden || !row.dataset.rendered) row.classList.add("is-entering");
        row.dataset.rendered = "true";
        index += 1;
      }
    });
    empty.hidden = filtered.length !== 0;
    document.querySelector(".version-timeline").hidden = filtered.length === 0;
    count.textContent = `共 ${filtered.length} 个版本${filtered.length !== rows.length ? ` / 已收录 ${rows.length} 个` : ""}`;
    document.getElementById("page-position").textContent = `${page} / ${totalPages}`;
    previous.disabled = page === 1;
    next.disabled = page === totalPages;
  }

  function filter() { page = 1; render(); }
  function reset() {
    search.value = ""; architecture.value = "all"; notesFilter.value = "all";
    selectControls.forEach(item => item.sync());
    filter();
  }
  function toggle(row, forceOpen) {
    const expanded = forceOpen ?? !row.classList.contains("is-expanded");
    const button = row.querySelector(".version-toggle");
    const panel = document.getElementById(button.getAttribute("aria-controls"));
    row.classList.toggle("is-expanded", expanded);
    button.setAttribute("aria-expanded", String(expanded));
    button.setAttribute("aria-label", `${expanded ? "收起" : "展开"} ${row.dataset.version} 更新日志`);
    panel.inert = !expanded;
    panel.setAttribute("aria-hidden", String(!expanded));
  }

  function openHash() {
    const target = window.location.hash;
    if (!/^#v\d+-\d+-\d+$/.test(target)) return;
    const row = document.getElementById(target.slice(1));
    if (!row || !rows.includes(row)) return;
    if (!matches().includes(row)) reset();
    page = Math.floor(matches().indexOf(row) / Number(pageSize.value)) + 1;
    render();
    toggle(row, true);
    row.scrollIntoView({ block: "start", behavior: "auto" });
  }

  rows.forEach(row => {
    toggle(row, false);
    row.querySelector(".version-toggle").addEventListener("click", () => toggle(row));
    row.querySelector(".version-header").addEventListener("click", event => {
      if (event.target.closest("a, button")) return;
      if (window.getSelection()?.toString()) return;
      toggle(row);
    });
  });
  search.addEventListener("input", filter);
  architecture.addEventListener("change", filter);
  notesFilter.addEventListener("change", filter);
  pageSize.addEventListener("change", filter);
  function turnPage(change) {
    page += change;
    render();
    document.getElementById("catalog").scrollIntoView({ block: "start", behavior: "auto" });
  }
  previous.addEventListener("click", () => turnPage(-1));
  next.addEventListener("click", () => turnPage(1));
  document.getElementById("reset-filters").addEventListener("click", reset);
  document.getElementById("clear-filters").addEventListener("click", () => { reset(); search.focus(); });
  window.addEventListener("hashchange", openHash);

  const themeSelect = document.getElementById("theme-select");
  const preference = window.matchMedia("(prefers-color-scheme: dark)");
  let theme = "system";
  try { theme = localStorage.getItem("shadowbot-theme") || "system"; } catch (_) { /* Optional storage. */ }
  if (!["system", "light", "dark"].includes(theme)) theme = "system";
  themeSelect.value = theme;
  selectControls.forEach(item => item.sync());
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
  render();
  openHash();
})();
