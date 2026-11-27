import { useQuery } from "@tanstack/react-query";
import { api, Dicts, Meta } from "./api";

export const useMeta = () => useQuery<Meta>({ queryKey: ["meta"], queryFn: () => api.get("/api/meta"), staleTime: Infinity });
export const useDicts = () => useQuery<Dicts>({ queryKey: ["dict"], queryFn: () => api.get("/api/dict") });
export const useKpiDefs = () => useQuery<any[]>({ queryKey: ["kpi-defs"], queryFn: () => api.get("/api/kpi-defs"), staleTime: Infinity });
export const useCoefSets = () => useQuery<any[]>({ queryKey: ["coef-sets"], queryFn: () => api.get("/api/coef-sets") });

// Имя элемента справочника по id
export function dictName(d: Dicts | undefined, id: number | null | undefined): string {
  if (!d || id == null) return "";
  for (const k of Object.keys(d)) {
    const it = d[k].find((x) => x.id === id);
    if (it) return it.name;
  }
  return "";
}
