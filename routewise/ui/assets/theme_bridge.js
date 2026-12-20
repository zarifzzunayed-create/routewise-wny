// RouteWise theme bridge.
//
// Streamlit draws the light and dark themes itself (see .streamlit/config.toml).
// This small script only does two things Streamlit doesn't offer from Python:
//
// 1. Marks the page with data-rw-theme="light" | "dark" (read from the app's
//    background color), so RouteWise's own CSS variables and the map follow
//    the active theme, including right after the driver switches.
// 2. Powers the in-app Appearance buttons: clicking one selects the matching
//    System / Light / Dark item in Streamlit's own ⋮ menu (stable test ids
//    stMainMenuButton and stMainMenuItem-theme-*). Streamlit then saves the
//    choice in this browser. If the menu can't be found, nothing breaks and
//    the ⋮ menu still works.
(() => {
  if (window.__routewiseThemeBridge) {
    window.__routewiseThemeBridge.refresh();
    return;
  }
  const STORE_KEY = "routewise.appearance";
  const root = document.documentElement;

  function isDarkBackground() {
    const app = document.querySelector('[data-testid="stApp"]');
    if (!app) return null;
    const rgb = (getComputedStyle(app).backgroundColor.match(/\d+(\.\d+)?/g) || []).slice(0, 3).map(Number);
    if (rgb.length < 3) return null;
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255 < 0.5;
  }

  function refresh() {
    const dark = isDarkBackground();
    if (dark !== null) {
      const mode = dark ? "dark" : "light";
      if (root.dataset.rwTheme !== mode) {
        root.dataset.rwTheme = mode;
        root.style.colorScheme = mode;
      }
    }
    const choice = localStorage.getItem(STORE_KEY) || "System";
    document.querySelectorAll("[data-rw-appearance]").forEach((button) => {
      button.setAttribute("aria-pressed", button.dataset.rwAppearance === choice ? "true" : "false");
    });
    document.querySelectorAll("[data-rw-appearance-unavailable]").forEach((note) => {
      note.hidden = !!document.querySelector('[data-testid="stMainMenuButton"]');
    });
  }

  function choose(name) {
    const menuButton = document.querySelector('[data-testid="stMainMenuButton"]');
    if (!menuButton) {
      refresh();
      return;
    }
    localStorage.setItem(STORE_KEY, name);
    root.classList.add("rw-switching-theme"); // hides the menu while we pick the item
    menuButton.click();
    let tries = 0;
    const menuOpen = () => !!document.querySelector('[data-testid="stMainMenuPopover"]');
    const closeMenu = (attempt = 0) => {
      if (!menuOpen() || attempt > 5) {
        root.classList.remove("rw-switching-theme");
        refresh();
        return;
      }
      // The theme items don't close Streamlit's menu, so close it ourselves.
      if (attempt === 0) menuButton.click();
      else document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      setTimeout(() => closeMenu(attempt + 1), 40);
    };
    const pick = () => {
      const item = document.querySelector(`[data-testid="stMainMenuItem-theme-${name}"]`);
      if (item) {
        item.click();
      } else if (++tries < 40) {
        setTimeout(pick, 25);
        return;
      }
      setTimeout(closeMenu, 30);
    };
    setTimeout(pick, 0);
  }

  document.addEventListener(
    "click",
    (event) => {
      const button = event.target.closest("[data-rw-appearance]");
      if (button) {
        event.preventDefault();
        choose(button.dataset.rwAppearance);
        return;
      }
      // Keep our buttons in sync when the driver uses the ⋮ menu directly.
      const item = event.target.closest('[data-testid^="stMainMenuItem-theme-"]');
      if (item && event.isTrusted) {
        localStorage.setItem(STORE_KEY, item.dataset.testid.replace("stMainMenuItem-theme-", ""));
      }
    },
    true,
  );

  setInterval(refresh, 300);
  refresh();
  window.__routewiseThemeBridge = { refresh };
})();
