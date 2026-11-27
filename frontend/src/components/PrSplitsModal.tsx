// PR: целиком или по аудиториям (МО и МИ на каждую аудиторию)
import { useEffect, useState } from "react";
import { ActionIcon, Button, Group, Modal, NumberInput, SegmentedControl, Select, Stack, Table, Text } from "@mantine/core";
import { IconPlus, IconTrash } from "@tabler/icons-react";
import { api, Dicts } from "../api";

export default function PrSplitsModal({ row, dicts, readOnly, onClose, onChanged }: { row: any | null; dicts: Dicts; readOnly: boolean; onClose: () => void; onChanged: () => void }) {
  const [mode, setMode] = useState("total");
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => { if (row) { setMode(row.pr_mode ?? "total"); setItems(row.splits.map((s: any) => ({ ...s }))); } }, [row]);
  if (!row) return null;
  const audiences = (dicts.audience ?? []).filter((a) => a.is_active).map((a) => ({ value: String(a.id), label: a.name }));
  const save = async () => {
    await api.patch(`/api/rows/${row.id}`, { pr_mode: mode });
    if (mode === "split") await api.put(`/api/rows/${row.id}/splits`, items.map((i) => ({ audience_id: i.audience_id, reach: i.reach ?? null, media_index: i.media_index ?? null })));
    onChanged();
    onClose();
  };
  const upd = (i: number, k: string, v: any) => setItems((s) => s.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  return (
    <Modal opened onClose={onClose} title="PR: показатели" size="lg">
      <Stack>
        <SegmentedControl value={mode} onChange={setMode} disabled={readOnly}
          data={[{ value: "total", label: "Целиком" }, { value: "split", label: "По аудиториям" }]} />
        {mode === "total" ? (
          <Text size="sm" c="dimmed">МО и МИ вводятся прямо в строке PR.</Text>
        ) : (
          <>
            <Table withTableBorder fz="sm">
              <Table.Thead><Table.Tr><Table.Th>Аудитория</Table.Th><Table.Th>Медиаохват</Table.Th><Table.Th>МИ</Table.Th><Table.Th /></Table.Tr></Table.Thead>
              <Table.Tbody>
                {items.map((it, i) => (
                  <Table.Tr key={i}>
                    <Table.Td><Select size="xs" data={audiences} value={it.audience_id ? String(it.audience_id) : null} disabled={readOnly}
                      onChange={(v) => upd(i, "audience_id", v ? Number(v) : null)} /></Table.Td>
                    <Table.Td><NumberInput size="xs" hideControls thousandSeparator=" " value={it.reach ?? ""} disabled={readOnly} onChange={(v) => upd(i, "reach", v === "" ? null : Number(v))} /></Table.Td>
                    <Table.Td><NumberInput size="xs" hideControls decimalSeparator="," value={it.media_index ?? ""} disabled={readOnly} onChange={(v) => upd(i, "media_index", v === "" ? null : Number(v))} /></Table.Td>
                    <Table.Td>{!readOnly && <ActionIcon variant="subtle" color="red" onClick={() => setItems((s) => s.filter((_, j) => j !== i))}><IconTrash size={14} /></ActionIcon>}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
            {!readOnly && <Button variant="light" size="xs" leftSection={<IconPlus size={14} />} onClick={() => setItems((s) => [...s, { audience_id: null, reach: null, media_index: null }])}>Аудитория</Button>}
          </>
        )}
        {!readOnly && <Group justify="flex-end"><Button onClick={save}>Сохранить</Button></Group>}
      </Stack>
    </Modal>
  );
}
