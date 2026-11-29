// Thème clair / sombre : choix mémorisé dans le navigateur (confort), sinon préférence du système.
const KEY = "afi-theme";
const read = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
export const currentTheme = () => document.documentElement.dataset.theme as "light" | "dark";
export function initTheme() {
  const t = read() ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  document.documentElement.dataset.theme = t;
}
export function toggleTheme() {
  const t = currentTheme() === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem(KEY, t); } catch { /* stockage indisponible */ }
  return t;
}
