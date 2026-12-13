"use client";

import { useEffect, useState } from "react";

const darkPreference = "(prefers-color-scheme: dark)";

function isDarkTheme(systemDark: boolean) {
  const theme = document.documentElement.dataset.theme;
  return theme === "dark" || (!theme && systemDark);
}

export function ThemeToggle() {
  const [dark, setDark] = useState<boolean>();

  useEffect(() => {
    const preference = window.matchMedia(darkPreference);
    const sync = () => setDark(isDarkTheme(preference.matches));
    sync();
    preference.addEventListener("change", sync);
    return () => preference.removeEventListener("change", sync);
  }, []);

  function toggle() {
    const theme = isDarkTheme(window.matchMedia(darkPreference).matches) ? "light" : "dark";
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("atl-theme", theme); } catch { /* Storage can be disabled. */ }
    setDark(theme === "dark");
  }

  return <button className="theme-toggle" type="button" aria-label="Dark theme" aria-pressed={dark}
    title="Toggle color theme" onClick={toggle}>
    <svg width="18" height="18" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.65" aria-hidden="true">
      <g className="theme-icon-sun"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></g>
      <path className="theme-icon-moon" d="M20.5 14a8.5 8.5 0 0 1-10.5-10.5A8.5 8.5 0 1 0 20.5 14Z"/>
    </svg>
  </button>;
}
