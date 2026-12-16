"use client";

import { useEffect, useRef } from "react";

const preference = "rtslab-density";

export function DensityPicker() {
  const picker = useRef<HTMLSelectElement>(null);
  useEffect(() => {
    let initial = "comfortable";
    try {
      if (localStorage.getItem(preference) === "compact") initial = "compact";
    } catch {
      // The control still works when browser storage is unavailable.
    }
    document.documentElement.dataset.density = initial;
    if (picker.current) picker.current.value = initial;
  }, []);

  return <label className="density-picker">
    <span className="sr-only">Interface density</span>
    <select ref={picker} defaultValue="comfortable" onChange={(event) => {
      const next = event.currentTarget.value;
      document.documentElement.dataset.density = next;
      try { localStorage.setItem(preference, next); } catch {}
    }}>
      <option value="comfortable">Comfortable</option>
      <option value="compact">Compact</option>
    </select>
  </label>;
}
