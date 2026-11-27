import { useMemo } from "react";
import { useComputedColorScheme } from "@mantine/core";
import { colorSchemeDark, themeQuartz } from "ag-grid-community";

export function useGridTheme() {
  const scheme = useComputedColorScheme("light");
  return useMemo(() => (scheme === "dark" ? themeQuartz.withPart(colorSchemeDark) : themeQuartz)
    .withParams({ fontSize: 13, headerFontSize: 12, spacing: 5, rowHeight: 32, headerHeight: 36 }), [scheme]);
}
