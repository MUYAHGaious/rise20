export const THEME_KEY = "rise20.theme";

/**
 * Runs before the page paints so the chosen theme never flashes.
 * The saved choice wins; otherwise the device setting is used.
 */
export const THEME_SCRIPT = `(function(){try{var t=localStorage.getItem("${THEME_KEY}");if(t!=="light"&&t!=="dark"){t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}document.documentElement.dataset.theme=t}catch(e){document.documentElement.dataset.theme="light"}})();`;
