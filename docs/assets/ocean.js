const host = document.getElementById("ascii-ocean");
const pause = document.getElementById("ocean-pause");
const hint = document.getElementById("ocean-hint");
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
let ocean;
let proximity;
let loading = false;
let generation = 0;
let cleanups = [];

function syncControls() {
  const paused = ocean?.root.querySelector(".ao-scene").dataset.paused === "true";
  pause.disabled = reduced.matches;
  pause.setAttribute("aria-pressed", String(paused));
  pause.textContent = reduced.matches ? "静态展示" : paused ? "播放动效" : "暂停动效";
  hint.textContent = reduced.matches ? "已跟随系统减少动态效果。" : "移动指针，或轻点水面。";
}

async function activate() {
  if (ocean || loading) return;
  loading = true;
  const current = ++generation;
  try {
    const { mount } = await import("./vendor/ascii-sharks/AsciiSharks.js");
    if (current !== generation) return;
    host.querySelector(".ocean-placeholder")?.remove();
    ocean = mount(host, {
      height: host.clientHeight,
      theme: document.body.dataset.theme === "dark" ? "dark" : "light",
      fishCount: 100,
      speed: 0.7,
      sharks: [{ kind: "hammerhead", size: 0.85 }, { kind: "classic", size: 0.7 }, { kind: "thresher", size: 0.6 }],
      showComposer: false,
    });
    const style = document.createElement("style");
    style.textContent = ".ao-scene{min-height:0;background:var(--surface)}.ao-canvas{mix-blend-mode:multiply}.ao-scene[data-theme=dark] .ao-canvas{mix-blend-mode:screen}.ao-canvas:focus-visible{outline:0}.ao-scene:has(.ao-canvas:focus-visible){outline:2px solid var(--focus);outline-offset:-6px}";
    ocean.root.append(style);
    const scene = ocean.root.querySelector(".ao-scene");
    scene.setAttribute("aria-label", "字符鲨鱼与鱼群");
    const canvas = ocean.root.querySelector("canvas");
    canvas.setAttribute("aria-label", "字符鲨鱼与鱼群。移动指针或点击水面与鱼群互动；空格暂停，方向键移动指针，回车激起水花，R 重新开始。");

    const theme = new MutationObserver(() => ocean.update({ theme: document.body.dataset.theme === "dark" ? "dark" : "light" }));
    theme.observe(document.body, { attributes: true, attributeFilter: ["data-theme"] });
    const state = new MutationObserver(syncControls);
    state.observe(scene, { attributes: true, attributeFilter: ["data-paused"] });
    const resize = new ResizeObserver(() => ocean.update({ height: host.clientHeight }));
    resize.observe(host);
    const toggle = () => ocean.update({ paused: scene.dataset.paused !== "true" });
    pause.addEventListener("click", toggle);
    reduced.addEventListener("change", syncControls);
    cleanups = [() => theme.disconnect(), () => state.disconnect(), () => resize.disconnect(), () => pause.removeEventListener("click", toggle), () => reduced.removeEventListener("change", syncControls)];
    pause.hidden = false;
    syncControls();
  } catch (error) {
    if (current === generation) {
      host.textContent = "字符海洋暂时未能载入。";
      console.error("Unable to load the ASCII ocean", error);
    }
  } finally {
    if (current === generation) loading = false;
  }
}

function observe() {
  proximity = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting)) {
      proximity.disconnect();
      activate();
    }
  }, { rootMargin: "240px" });
  proximity.observe(host);
}

window.addEventListener("pagehide", () => {
  generation++;
  loading = false;
  proximity?.disconnect();
  cleanups.forEach(cleanup => cleanup());
  cleanups = [];
  ocean?.destroy();
  ocean = undefined;
  pause.hidden = true;
});
window.addEventListener("pageshow", event => { if (event.persisted) observe(); });
observe();
