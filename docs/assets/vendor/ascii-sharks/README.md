# ASCII Sharks

Full vanilla source downloaded from LeiBox's `ascii-sharks` component package.

- Component: https://leibox.pantoria.cn/docs/animations/ascii-sharks
- Original simulation: https://github.com/stackedlol/ascii-sharks/tree/a0074c16a106f0abc665fe9712ca445f8f98ad8e
- Copyright (c) 2026 drewdi, MIT. Font (OFL) and Lucide (ISC) notices are preserved in `AsciiSharksEngine.js`.

Local integration: explicit `.js` runtime import for native browser modules; the scene uses a `div` to fit inside the catalog's `main`; interaction status announcements are translated to Chinese. The complete engine, wrapper and shared lifecycle source are included. `AsciiSharks.js` and `motion-runtime.js` are generated from the included TypeScript with `node scripts/build-motion.mjs` (Node.js 24+). The checked-in JavaScript runs directly on GitHub Pages, with no build dependencies.

Page-specific full-viewport background layout, theme synchronization and controls live in `../../ocean.js`. The background is decorative, excluded from keyboard navigation and accessibility output, and never intercepts pointer input. Passive page listeners relay pointer movement and empty-space clicks to the simulation. The unrelated composer is disabled. Animation pauses when the page is hidden and for reduced-motion preferences; page removal destroys the controller, observers and input listeners.
