// Таблица строк одного блока МП (AG Grid).
// Белые ячейки — ввод, серые — расчёт backend, жёлтые — расчёт, перезаписанный вручную.
import { useMemo } from "react";
import { AgGridReact } from "ag-grid-react";
import { ColDef, themeQuartz, colorSchemeDark } from "ag-grid-community";
import { useComputedColorScheme } from "@mantine/core";
import { api, Dicts, Meta } from "../api";
import { fmtDec, fmtInt, fmtPct, parseNum } from "../format";

type Props = {
  block: any;            // блок из /api/versions/{id} (сырые данные)
  calcBlock: any;        // тот же блок из расчёта
  months: any[];         // месяцы сетки (для «месяца исполнения»)
  meta: Meta;
  dicts: Dicts;
  readOnly: boolean;
  onChanged: () => void;
  onRowAction: (action: "splits", row: any) => void;
};

// Колонки по разделам
const SECTION_COLUMNS: Record<string, string[]> = {
  PAID: ["channel", "format", "content_type", "scheme", "units", "budget", "cpm", "reach", "cr_view", "cpv", "views", "subsidized", "active", "views50", "depth", "to_organic", "is_conditional"],
  ORGANIC: ["channel", "title", "format", "scheme", "units", "org_pct", "org_per_unit", "reach", "views", "subsidized", "active", "views50", "depth", "is_conditional"],
  TV: ["channel", "platform", "format", "scheme", "units", "budget", "views", "reach", "subsidized", "active", "views50", "exec_month", "is_conditional"],
  PR: ["channel", "title", "budget", "reach", "media_index", "pr_mode", "exec_month", "is_conditional"],
  OUTDOOR: ["title", "channel", "platform", "format", "budget", "reach", "start_date", "end_date", "is_conditional"],
  BLOGGERS: ["title", "channel", "platform", "format", "content_type", "scheme", "units", "budget", "cpm", "reach", "cr_view", "cpv", "views", "subsidized", "active", "views50", "depth", "exec_month", "is_conditional"],
  CUSTOM: ["title", "channel", "platform", "format", "content_type", "scheme", "units", "budget", "cpm", "reach", "cr_view", "cpv", "views", "subsidized", "active", "views50", "depth", "media_index", "exec_month", "is_conditional"],
};

const PERCENT = new Set(["cr_view", "depth"]);   // хранятся долей, показываются в %
const DECIMAL = new Set(["cpm", "cpv", "media_index", "org_pct"]);
const DICT_COLS: Record<string, { kind: string; key: string; header: string }> = {
  channel: { kind: "channel", key: "channel_id", header: "Канал" },
  platform: { kind: "platform", key: "platform_id", header: "Площадка" },
  format: { kind: "format", key: "format_id", header: "Формат" },
  content_type: { kind: "content_type", key: "content_type_id", header: "Тип контента" },
};

export default function BlockGrid({ block, calcBlock, months, meta, dicts, readOnly, onChanged, onRowAction }: Props) {
  const scheme = useComputedColorScheme("light");
  const theme = useMemo(() => (scheme === "dark" ? themeQuartz.withPart(colorSchemeDark) : themeQuartz)
    .withParams({ fontSize: 13, headerFontSize: 12, spacing: 5, rowHeight: 32, headerHeight: 36 }), [scheme]);
  const schemeInputs = useMemo(() => Object.fromEntries(meta.schemes.map((s) => [s.code, new Set(s.inputs)])), [meta]);
  const schemeName = useMemo(() => Object.fromEntries(meta.schemes.map((s) => [s.code, s.name])), [meta]);

  const rows = useMemo(() => block.rows.map((r: any) => ({
    raw: r, calc: calcBlock?.rows.find((c: any) => c.id === r.id) ?? {},
  })), [block, calcBlock]);
  const total = calcBlock?.total ?? {};

  const save = async (rowId: number, patch: any) => { await api.patch(`/api/rows/${rowId}`, patch); onChanged(); };

  const columns = useMemo<ColDef[]>(() => {
    const cols: ColDef[] = [];
    const fieldNames = meta.fields;
    for (const key of SECTION_COLUMNS[block.section] ?? SECTION_COLUMNS.CUSTOM) {
      if (DICT_COLS[key]) {
        const d = DICT_COLS[key];
        const items = (dicts[d.kind] ?? []).filter((x) => x.is_active);
        cols.push({
          headerName: d.header, colId: key, minWidth: 140, flex: 1.2, pinned: key === "channel" ? "left" : undefined,
          editable: (p) => !readOnly && !p.node.rowPinned,
          valueGetter: (p) => (p.node?.rowPinned ? (key === "channel" ? "Итого блока" : "") : p.data.calc[key] ?? ""),
          cellEditor: "agSelectCellEditor",
          cellEditorParams: { values: ["", ...items.map((i) => i.name)] },
          valueSetter: (p) => {
            const it = items.find((i) => i.name === p.newValue);
            save(p.data.raw.id, { [d.key]: it ? it.id : null });
            return false;
          },
          tooltipValueGetter: (p) => (p.data?.calc?.issues?.length ? p.data.calc.issues.join("; ") : undefined),
          cellClass: (p) => (p.data?.calc?.issues?.length && key === "channel" ? "cell-issue" : ""),
        });
      } else if (key === "scheme") {
        cols.push({
          headerName: "Схема", colId: key, minWidth: 150, flex: 1,
          editable: (p) => !readOnly && !p.node.rowPinned,
          valueGetter: (p) => (p.node?.rowPinned ? "" : schemeName[p.data.raw.scheme]),
          cellEditor: "agSelectCellEditor", cellEditorParams: { values: meta.schemes.map((s) => s.name) },
          valueSetter: (p) => {
            const s = meta.schemes.find((x) => x.name === p.newValue);
            if (s) save(p.data.raw.id, { scheme: s.code });
            return false;
          },
        });
      } else if (key === "title") {
        cols.push({
          headerName: "Название", colId: key, minWidth: 140, flex: 1.2,
          editable: (p) => !readOnly && !p.node.rowPinned,
          valueGetter: (p) => (p.node?.rowPinned ? (block.section === "OUTDOOR" ? "Итого блока" : "") : p.data.raw.title ?? ""),
          valueSetter: (p) => { save(p.data.raw.id, { title: p.newValue || null }); return false; },
        });
      } else if (key === "exec_month") {
        cols.push({
          headerName: "Месяц исполнения", colId: key, minWidth: 140, flex: 1,
          editable: (p) => !readOnly && !p.node.rowPinned,
          valueGetter: (p) => (p.node?.rowPinned ? "" : p.data.raw.exec_month == null ? "старт продвижения" : months[p.data.raw.exec_month]?.label),
          cellEditor: "agSelectCellEditor", cellEditorParams: { values: ["старт продвижения", ...months.map((m) => m.label)] },
          valueSetter: (p) => {
            const i = months.findIndex((m) => m.label === p.newValue);
            save(p.data.raw.id, { exec_month: i >= 0 ? i : null });
            return false;
          },
        });
      } else if (key === "start_date" || key === "end_date") {
        cols.push({
          headerName: key === "start_date" ? "Дата старта" : "Дата окончания", colId: key, minWidth: 130, flex: 1,
          editable: (p) => !readOnly && !p.node.rowPinned, cellEditor: "agDateStringCellEditor",
          valueGetter: (p) => (p.node?.rowPinned ? "" : p.data.raw[key] ?? ""),
          valueFormatter: (p) => (p.value ? String(p.value).split("-").reverse().join(".") : ""),
          valueSetter: (p) => { save(p.data.raw.id, { [key]: p.newValue || null }); return false; },
        });
      } else if (key === "pr_mode") {
        cols.push({
          headerName: "Режим PR", colId: key, minWidth: 150, flex: 1,
          valueGetter: (p) => (p.node?.rowPinned ? "" : p.data.raw.pr_mode === "split" ? "по аудиториям ✎" : "целиком ✎"),
          onCellClicked: (p) => { if (!p.node.rowPinned) onRowAction("splits", p.data.raw); },
          cellStyle: { cursor: "pointer", color: "var(--mantine-color-indigo-6)" },
        });
      } else if (key === "to_organic") {
        cols.push({
          headerName: "В органику", colId: key, width: 104,
          editable: (p) => !readOnly && !p.node.rowPinned,
          cellRenderer: "agCheckboxCellRenderer", cellEditor: "agCheckboxCellEditor",
          valueGetter: (p) => (p.node?.rowPinned ? null : p.data.raw.to_organic !== false),
          valueSetter: (p) => { save(p.data.raw.id, { to_organic: !!p.newValue }); return false; },
          headerTooltip: "Строка входит в базу органики: % органики считается от МО платных строк своего формата с этой галочкой",
        });
      } else if (key === "is_conditional") {
        cols.push({
          headerName: "Условно", colId: key, width: 90,
          editable: (p) => !readOnly && !p.node.rowPinned,
          cellRenderer: "agCheckboxCellRenderer", cellEditor: "agCheckboxCellEditor",
          valueGetter: (p) => (p.node?.rowPinned ? null : !!p.data.raw.is_conditional),
          valueSetter: (p) => { save(p.data.raw.id, { is_conditional: !!p.newValue }); return false; },
          headerTooltip: "Условная строка (например, ТВ «если будет»): в итоги не входит, пока не включено «учитывать условные»",
        });
      } else {
        // числовые поля
        const pctField = PERCENT.has(key);
        cols.push({
          headerName: fieldNames[key] ?? key, colId: key, minWidth: 96, flex: 1, type: "rightAligned",
          editable: (p) => !readOnly && !p.node.rowPinned,
          valueGetter: (p) => {
            const v = p.node?.rowPinned ? total[key] : p.data.calc[key];
            return v == null ? null : pctField ? v * 100 : v;
          },
          valueFormatter: (p) => (p.value == null ? "" : pctField ? fmtPct(p.value / 100) : DECIMAL.has(key) ? fmtDec(p.value) : fmtInt(p.value)),
          valueParser: (p) => parseNum(p.newValue),
          valueSetter: (p) => {
            const raw = p.data.raw;
            let v = p.newValue as number | null;
            if (v != null && pctField) v = v / 100;
            const isInput = raw.scheme === "MANUAL" || schemeInputs[raw.scheme]?.has(key) || key === "org_pct" || key === "org_per_unit";
            const manual: string[] = raw.manual_fields ?? [];
            if (isInput) save(raw.id, { [key]: v });
            else if (v == null) save(raw.id, { [key]: null, manual_fields: manual.filter((f) => f !== key) });
            else save(raw.id, { [key]: v, manual_fields: Array.from(new Set([...manual, key])) });
            return false;
          },
          cellClass: (p) => {
            if (p.node.rowPinned) return "";
            const raw = p.data.raw;
            if ((raw.manual_fields ?? []).includes(key)) return "cell-manual";
            const isInput = raw.scheme === "MANUAL" || schemeInputs[raw.scheme]?.has(key)
              || (key === "org_pct" && raw.scheme === "ORG_PCT") || (key === "org_per_unit" && raw.scheme === "ORG_UNIT");
            return isInput ? "cell-input" : "cell-calc";
          },
          tooltipValueGetter: (p) => ((p.data?.raw?.manual_fields ?? []).includes(key) ? "Значение введено вручную. Очистите ячейку, чтобы вернуть расчёт." : undefined),
        });
      }
    }
    if (!readOnly) {
      cols.push({
        headerName: "", colId: "del", width: 44, pinned: "right", sortable: false,
        cellRenderer: (p: any) => (p.node.rowPinned ? null :
          <span title="Удалить строку" style={{ cursor: "pointer", color: "var(--mantine-color-red-6)" }}
            onClick={async () => { await api.del(`/api/rows/${p.data.raw.id}`); onChanged(); }}>✕</span>),
      });
    }
    return cols;
  }, [block, meta, dicts, readOnly, months, total, schemeInputs, schemeName]);

  return (
    <div style={{ width: "100%" }}>
      <AgGridReact
        theme={theme}
        rowData={rows}
        columnDefs={columns}
        getRowId={(p) => String(p.data.raw.id)}
        pinnedBottomRowData={[{ raw: { id: -1 }, calc: {} }]}
        domLayout="autoHeight"
        singleClickEdit
        stopEditingWhenCellsLoseFocus
        tooltipShowDelay={300}
        suppressColumnVirtualisation
        rowClassRules={{ "row-conditional": (p) => !!p.data?.raw?.is_conditional }}
        defaultColDef={{ sortable: false, resizable: true, suppressMovable: true }}
      />
    </div>
  );
}
