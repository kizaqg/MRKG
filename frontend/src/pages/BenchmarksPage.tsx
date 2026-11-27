// Бенчмарки: план/факт прошлых проектов, стоимость контакта считается автоматически
import { Button, Group, Stack, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { AgGridReact } from "ag-grid-react";
import { IconPlus } from "@tabler/icons-react";
import { api } from "../api";
import { fmtDec, fmtInt, fmtPct, parseNum } from "../format";
import { useGridTheme } from "../components/useGridTheme";

export default function BenchmarksPage() {
  const theme = useGridTheme();
  const { data = [], refetch } = useQuery<any[]>({ queryKey: ["benchmarks"], queryFn: () => api.get("/api/benchmarks") });
  const save = async (id: number, patch: any) => { await api.patch(`/api/benchmarks/${id}`, patch); refetch(); };
  const num = (field: string, header: string, pct = false) => ({
    headerName: header, field, editable: true, type: "rightAligned", flex: 1,
    valueGetter: (p: any) => (p.data[field] == null ? null : pct ? p.data[field] * 100 : p.data[field]),
    valueFormatter: (p: any) => (p.value == null ? "" : pct ? fmtPct(p.value / 100) : fmtInt(p.value)),
    valueParser: (p: any) => parseNum(p.newValue),
    valueSetter: (p: any) => { save(p.data.id, { [field]: p.newValue == null ? null : pct ? p.newValue / 100 : p.newValue }); return false; },
  });
  const calc = (field: string, header: string) => ({ headerName: header, field, type: "rightAligned", flex: 1, cellClass: "cell-calc", valueFormatter: (p: any) => fmtDec(p.value) });
  const cols: any[] = [
    { headerName: "Проект", field: "project_name", editable: true, flex: 1.5, valueSetter: (p: any) => { save(p.data.id, { project_name: p.newValue }); return false; } },
    { headerName: "Год", field: "year", editable: true, width: 90, valueParser: (p: any) => parseNum(p.newValue), valueSetter: (p: any) => { save(p.data.id, { year: p.newValue }); return false; } },
    { headerName: "Вид", field: "kind", editable: true, width: 100, cellEditor: "agSelectCellEditor", cellEditorParams: { values: ["план", "факт"] }, valueSetter: (p: any) => { save(p.data.id, { kind: p.newValue }); return false; } },
    num("budget", "Бюджет, ₽"), num("reach", "Медиаохват"), num("subsidized", "Субсидийные"), num("active", "Активные"), num("depth", "Глубина", true),
    calc("per_reach", "₽ за 1 МО"), calc("per_subsidized", "₽ за субсидийного"), calc("per_active", "₽ за активного"),
    { headerName: "", width: 44, cellRenderer: (p: any) => <span style={{ cursor: "pointer", color: "var(--mantine-color-red-6)" }} title="Удалить"
        onClick={async () => { await api.del(`/api/benchmarks/${p.data.id}`); refetch(); }}>✕</span> },
  ];
  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Бенчмарки</Title>
        <Button leftSection={<IconPlus size={16} />} onClick={async () => { await api.post("/api/benchmarks", {}); refetch(); }}>Добавить</Button>
      </Group>
      <Text size="sm" c="dimmed">Пока вносятся вручную. Позже (Этап 5) — из фактов проектов в программе.</Text>
      <AgGridReact theme={theme} rowData={data} columnDefs={cols} getRowId={(p) => String(p.data.id)} domLayout="autoHeight" singleClickEdit stopEditingWhenCellsLoseFocus />
    </Stack>
  );
}
