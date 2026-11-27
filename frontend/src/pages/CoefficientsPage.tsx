// Реестр коэффициентов: наборы с датой вступления. Набор, закреплённый за утверждённым МП, не меняется —
// для новой методики создаётся новый набор на основе существующего.
import { useEffect, useMemo, useState } from "react";
import { Alert, Badge, Button, Group, Modal, Select, Stack, Text, TextInput, Title } from "@mantine/core";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AgGridReact } from "ag-grid-react";
import { IconCopy, IconPlus } from "@tabler/icons-react";
import { api } from "../api";
import { fmtDate, fmtNum, parseNum } from "../format";
import { useCoefSets, useDicts, useMeta } from "../hooks";
import { useGridTheme } from "../components/useGridTheme";
import { TextField } from "../components/fields";

export default function CoefficientsPage() {
  const theme = useGridTheme();
  const qc = useQueryClient();
  const { data: meta } = useMeta();
  const { data: dicts } = useDicts();
  const { data: sets = [], refetch: refetchSets } = useCoefSets();
  const [setId, setSetId] = useState<string | null>(null);
  const [newOpen, setNewOpen] = useState(false);
  useEffect(() => { if (!setId && sets.length) setSetId(String((sets.find((s) => s.is_active) ?? sets[0]).id)); }, [sets, setId]);
  const current = sets.find((s) => String(s.id) === setId);
  const { data: coefs = [], refetch } = useQuery<any[]>({
    queryKey: ["coefs", setId], queryFn: () => api.get(`/api/coef-sets/${setId}/coefficients`), enabled: !!setId,
  });
  const locked = !!current?.locked_by?.length;
  const save = async (id: number, patch: any) => { await api.patch(`/api/coefficients/${id}`, patch); refetch(); qc.invalidateQueries({ queryKey: ["version"] }); };

  const cols = useMemo(() => {
    if (!meta || !dicts) return [];
    const sectionName = Object.fromEntries(meta.sections.map((s) => [s.code, s.name]));
    const dictCol = (field: string, kind: string, header: string) => {
      const items = dicts[kind] ?? [];
      return {
        headerName: header, colId: field, editable: !locked, flex: 1.2, minWidth: 130,
        valueGetter: (p: any) => items.find((i) => i.id === p.data[field])?.name ?? "все",
        cellEditor: "agSelectCellEditor", cellEditorParams: { values: ["все", ...items.filter((i) => i.is_active).map((i) => i.name)] },
        valueSetter: (p: any) => { save(p.data.id, { [field]: items.find((i) => i.name === p.newValue)?.id ?? null }); return false; },
      };
    };
    const enumCol = (field: string, header: string, map: Record<string, string>, allowAll: boolean) => ({
      headerName: header, colId: field, editable: !locked, flex: 1, minWidth: 120,
      valueGetter: (p: any) => (p.data[field] ? map[p.data[field]] : "все"),
      cellEditor: "agSelectCellEditor", cellEditorParams: { values: [...(allowAll ? ["все"] : []), ...Object.values(map)] },
      valueSetter: (p: any) => { const code = Object.keys(map).find((k) => map[k] === p.newValue) ?? null; save(p.data.id, { [field]: code }); return false; },
    });
    return [
      enumCol("traffic", "Трафик (раздел)", sectionName, true),
      dictCol("channel_id", "channel", "Канал"),
      dictCol("format_id", "format", "Формат"),
      dictCol("content_type_id", "content_type", "Тип контента"),
      dictCol("platform_id", "platform", "Площадка"),
      enumCol("metric", "Метрика", meta.metrics, false),
      enumCol("base", "База", meta.bases, false),
      { headerName: "Значение", field: "value", editable: !locked, type: "rightAligned", width: 120, cellClass: "cell-input",
        valueFormatter: (p: any) => fmtNum(p.value), valueParser: (p: any) => parseNum(p.newValue),
        valueSetter: (p: any) => { if (p.newValue != null) save(p.data.id, { value: p.newValue }); return false; } },
      { headerName: "Комментарий", field: "note", editable: !locked, flex: 2, minWidth: 180,
        valueSetter: (p: any) => { save(p.data.id, { note: p.newValue || null }); return false; } },
      ...(locked ? [] : [{ headerName: "", width: 44, cellRenderer: (p: any) => <span style={{ cursor: "pointer", color: "var(--mantine-color-red-6)" }} title="Удалить"
        onClick={async () => { await api.del(`/api/coefficients/${p.data.id}`); refetch(); }}>✕</span> }]),
    ];
  }, [meta, dicts, locked, setId]);

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Коэффициенты</Title>
        <Button leftSection={<IconCopy size={16} />} onClick={() => setNewOpen(true)} disabled={!current}>Новый набор на основе текущего</Button>
      </Group>
      <Group align="flex-end">
        <Select label="Набор" w={380} value={setId} onChange={setSetId}
          data={sets.map((s) => ({ value: String(s.id), label: `${s.title} — с ${fmtDate(s.valid_from)}${s.is_active ? " (действующий)" : ""}` }))} />
        {current?.is_active && <Badge color="green" variant="light" mb={6}>Действующий: по нему считаются черновики</Badge>}
      </Group>
      {current && (
        <Group align="flex-end">
          <TextField label="Название набора" value={current.title} w={300} onSave={async (v) => { if (v) { await api.patch(`/api/coef-sets/${current.id}`, { title: v }); refetchSets(); } }} />
          <TextField label="Описание изменений" value={current.comment} w={520} onSave={async (v) => { await api.patch(`/api/coef-sets/${current.id}`, { comment: v }); refetchSets(); }} />
        </Group>
      )}
      {locked && (
        <Alert color="gray" py="xs">
          Набор закреплён за утверждёнными МП ({current.locked_by.join("; ")}) и не меняется. Чтобы поменять методику, создайте новый набор на его основе — с даты вступления по нему будут считаться черновики.
        </Alert>
      )}
      <Text size="sm" c="dimmed">«все» в ключе — коэффициент подходит для любых значений. Если подходят несколько строк, берётся самая точная (больше заполненных полей ключа).</Text>
      <AgGridReact theme={theme} rowData={coefs} columnDefs={cols as any} getRowId={(p) => String(p.data.id)} domLayout="autoHeight"
        singleClickEdit stopEditingWhenCellsLoseFocus defaultColDef={{ resizable: true, sortable: true }} />
      {!locked && current && (
        <Button variant="light" w="fit-content" leftSection={<IconPlus size={16} />}
          onClick={async () => { await api.post(`/api/coef-sets/${current.id}/coefficients`, { metric: "active", base: "reach", value: 0 }); refetch(); }}>
          Коэффициент
        </Button>
      )}
      <NewSetModal opened={newOpen} source={current} onClose={() => setNewOpen(false)}
        onDone={(id) => { refetchSets(); setSetId(String(id)); }} />
    </Stack>
  );
}

function NewSetModal({ opened, source, onClose, onDone }: { opened: boolean; source: any; onClose: () => void; onDone: (id: number) => void }) {
  const [title, setTitle] = useState("");
  const [from, setFrom] = useState(new Date().toISOString().slice(0, 10));
  const [comment, setComment] = useState("");
  const create = async () => {
    const r = await api.post("/api/coef-sets", { title, valid_from: from, comment: comment || null, copy_from_id: source.id });
    onDone(r.id);
    onClose();
  };
  return (
    <Modal opened={opened} onClose={onClose} title="Новый набор коэффициентов">
      <Stack>
        <Text size="sm">Копия набора «{source?.title}». Старый набор останется в истории.</Text>
        <TextInput label="Название" placeholder="Апдейт от …" value={title} onChange={(e) => setTitle(e.currentTarget.value)} />
        <TextInput label="Действует с" type="date" value={from} onChange={(e) => setFrom(e.currentTarget.value)} />
        <TextInput label="Что меняется" value={comment} onChange={(e) => setComment(e.currentTarget.value)} />
        <Button disabled={!title.trim()} onClick={create}>Создать</Button>
      </Stack>
    </Modal>
  );
}
