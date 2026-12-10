const host = document.getElementById("ascii-ocean");
const pause = document.getElementById("ocean-pause");
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
let ocean;
let loading = false;
let generation = 0;
let cleanups = [];

function syncControls() {
  const paused = ocean?.root.querySelector(".ao-scene").dataset.paused === "true";
  pause.disabled = reduced.matches;
  pause.setAttribute("aria-pressed", String(paused || reduced.matches));
  const label = reduced.matches ? "背景已跟随系统减少动态效果" : paused ? "播放背景动效" : "暂停背景动效";
  pause.setAttribute("aria-label", label);
  pause.title = label;
}

async function activate() {
  if (ocean || loading) return;
  loading = true;
  const current = ++generation;
  try {
    const { mount } = await import("./vendor/ascii-sharks/AsciiSharks.js");
    if (current !== generation) return;
    ocean = mount(host, {
      height: host.clientHeight,
      theme: document.body.dataset.theme === "dark" ? "dark" : "light",
      fishCount: window.innerWidth < 600 ? 80 : 160,
      speed: 0.6,
      sharks: [{ kind: "hammerhead", size: 1 }, { kind: "classic", size: 0.85 }, { kind: "thresher", size: 0.7 }],
      showComposer: false,
    });
    const style = document.createElement("style");
    style.textContent = ".ao-scene{min-height:0;background:var(--canvas)}.ao-canvas{outline:none;mix-blend-mode:multiply}.ao-scene[data-theme=dark] .ao-canvas{mix-blend-mode:screen}";
    ocean.root.append(style);
    const scene = ocean.root.querySelector(".ao-scene");
    scene.setAttribute("aria-label", "字符鲨鱼与鱼群");
    const canvas = ocean.root.querySelector("canvas");
    canvas.tabIndex = -1;

    const theme = new MutationObserver(() => ocean.update({ theme: document.body.dataset.theme === "dark" ? "dark" : "light" }));
    theme.observe(document.body, { attributes: true, attributeFilter: ["data-theme"] });
    const state = new MutationObserver(syncControls);
    state.observe(scene, { attributes: true, attributeFilter: ["data-paused"] });
    const resize = new ResizeObserver(() => ocean.update({ height: host.clientHeight }));
    resize.observe(host);
    const toggle = () => ocean.update({ paused: scene.dataset.paused !== "true" });
    pause.addEventListener("click", toggle);
    reduced.addEventListener("change", syncControls);
    // Observe page input without intercepting links, controls or touch scrolling.
    const point = event => canvas.dispatchEvent(new PointerEvent("pointermove", { clientX: event.clientX, clientY: event.clientY, pointerType: event.pointerType }));
    const leave = event => { if (!event.relatedTarget) scene.dispatchEvent(new PointerEvent("pointerleave")); };
    const splash = event => {
      if (event.target.closest("a, button, input, select, label, .version-card, .select-control")) return;
      canvas.dispatchEvent(new MouseEvent("click", { clientX: event.clientX, clientY: event.clientY }));
    };
    window.addEventListener("pointermove", point, { passive: true });
    window.addEventListener("pointerout", leave, { passive: true });
    window.addEventListener("click", splash, { passive: true });
    cleanups = [() => theme.disconnect(), () => state.disconnect(), () => resize.disconnect(), () => pause.removeEventListener("click", toggle), () => reduced.removeEventListener("change", syncControls), () => window.removeEventListener("pointermove", point), () => window.removeEventListener("pointerout", leave), () => window.removeEventListener("click", splash)];
    pause.hidden = false;
    syncControls();
  } catch (error) {
    if (current === generation) {
      console.error("Unable to load the ASCII ocean", error);
    }
  } finally {
    if (current === generation) loading = false;
  }
}

window.addEventListener("pagehide", () => {
  generation++;
  loading = false;
  cleanups.forEach(cleanup => cleanup());
  cleanups = [];
  ocean?.destroy();
  ocean = undefined;
  pause.hidden = true;
});
window.addEventListener("pageshow", event => { if (event.persisted) activate(); });
activate();
