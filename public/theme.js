// Run before first paint, including the static Pages build.
(() => {
  const valid = (value) => ["light", "dark", "system"].includes(value);
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: dark)");
  const apply = (mode) => {
    root.dataset.mode = mode;
    root.dataset.theme =
      mode === "system" ? (system.matches ? "dark" : "light") : mode;
    window.dispatchEvent(new Event("iter-theme"));
  };
  let mode = "dark";
  try {
    mode =
      localStorage.iterTheme ||
      (localStorage.iterLight === "yes" ? "light" : "dark");
  } catch {}
  const url = new URL(location.href);
  const incoming = url.searchParams.get("theme");
  if (valid(incoming)) {
    mode = incoming;
    url.searchParams.delete("theme");
    history.replaceState(null, "", url);
  }
  const set = (value) => {
    if (!valid(value)) return;
    try {
      localStorage.iterTheme = value;
    } catch {}
    apply(value);
  };
  if (valid(incoming)) set(mode);
  else apply(valid(mode) ? mode : "dark");
  addEventListener("iter-set-theme", (e) => set(e.detail));
  addEventListener("storage", (e) => {
    if (e.key === "iterTheme" && valid(e.newValue)) apply(e.newValue);
  });
  system.addEventListener("change", () => {
    if (root.dataset.mode === "system") apply("system");
  });
})();
