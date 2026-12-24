"use client";

import { useEffect, useState } from "react";
import { useUiStore } from "@/store/ui-store";

export function ThemeToggle() {
  const theme = useUiStore((state) => state.theme);
  const setTheme = useUiStore((state) => state.setTheme);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    let active = true;
    void Promise.resolve(useUiStore.persist.rehydrate())
      .catch(() => undefined)
      .then(() => {
        if (!active) return;
        document.documentElement.dataset.theme = useUiStore.getState().theme;
        setHydrated(true);
      });

    return () => {
      active = false;
    };
  }, []);

  function toggleTheme() {
    const nextTheme = theme === "dark" ? "light" : "dark";
    setTheme(nextTheme);
    document.documentElement.dataset.theme = nextTheme;
  }

  return (
    <button
      aria-label={hydrated ? `Switch to ${theme === "dark" ? "light" : "dark"} theme` : "Toggle color theme"}
      aria-pressed={hydrated && theme === "light"}
      className="theme-toggle"
      onClick={toggleTheme}
      type="button"
    >
      <span aria-hidden="true">{theme === "dark" ? "☼" : "☾"}</span>
    </button>
  );
}