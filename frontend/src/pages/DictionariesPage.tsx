// Справочники: добавление, переименование, скрытие (без удаления — чтобы не ломать старые МП)
import { useState } from "react";
import { ActionIcon, Button, Group, Select, Stack, Switch, Table, Tabs, Text, TextInput, Title } from "@mantine/core";
import { useQueryClient } from "@tanstack/react-query";
import { IconPlus } from "@tabler/icons-react";
import { api } from "../api";
import { useDicts, useMeta } from "../hooks";
import { TextField } from "../components/fields";

export default function DictionariesPage() {
  const { data: meta } = useMeta();
  const { data: dicts } = useDicts();
  const qc = useQueryClient();
  if (!meta || !dicts) return null;
  const refresh = () => qc.invalidateQueries({ queryKey: ["dict"] });
  return (
    <Stack>
      <Title order={2}>Справочники</Title>
      <Text size="sm" c="dimmed">Элементы не удаляются, а скрываются: скрытые не предлагаются в новых строках, но остаются в старых МП.</Text>
      <Tabs defaultValue="audience">
        <Tabs.List>{Object.entries(meta.dict_kinds).map(([k, n]) => <Tabs.Tab key={k} value={k}>{n} <Text span c="dimmed" size="xs">{(dicts[k] ?? []).length}</Text></Tabs.Tab>)}</Tabs.List>
        {Object.keys(meta.dict_kinds).map((kind) => (
          <Tabs.Panel key={kind} value={kind} pt="sm">
            <DictTable kind={kind} items={dicts[kind] ?? []} channels={dicts.channel ?? []} onChanged={refresh} />
          </Tabs.Panel>
        ))}
      </Tabs>
    </Stack>
  );
}

function DictTable({ kind, items, channels, onChanged }: { kind: string; items: any[]; channels: any[]; onChanged: () => void }) {
  const [name, setName] = useState("");
  const [parent, setParent] = useState<string | null>(null);
  const add = async () => {
    await api.post(`/api/dict/${kind}`, { name: name.trim(), parent_id: parent ? Number(parent) : null });
    setName("");
    onChanged();
  };
  const upd = async (id: number, patch: any) => { await api.patch(`/api/dict/items/${id}`, patch); onChanged(); };
  const chOpts = channels.map((c) => ({ value: String(c.id), label: c.name }));
  return (
    <Stack maw={760}>
      <Group align="flex-end">
        <TextInput label="Новый элемент" value={name} onChange={(e) => setName(e.currentTarget.value)} w={300}
          onKeyDown={(e) => e.key === "Enter" && name.trim() && add()} />
        {kind === "platform" && <Select label="Канал" data={chOpts} value={parent} onChange={setParent} clearable w={220} />}
        <ActionIcon size="lg" disabled={!name.trim()} onClick={add} title="Добавить"><IconPlus size={18} /></ActionIcon>
      </Group>
      <Table withTableBorder striped>
        <Table.Thead><Table.Tr><Table.Th>Название</Table.Th>{kind === "platform" && <Table.Th>Канал</Table.Th>}<Table.Th w={120}>Активен</Table.Th></Table.Tr></Table.Thead>
        <Table.Tbody>
          {items.map((i) => (
            <Table.Tr key={i.id} style={{ opacity: i.is_active ? 1 : 0.5 }}>
              <Table.Td><TextField label="" value={i.name} onSave={(v) => v && upd(i.id, { name: v })} /></Table.Td>
              {kind === "platform" && <Table.Td><Select data={chOpts} value={i.parent_id ? String(i.parent_id) : null} clearable
                onChange={(v) => upd(i.id, { parent_id: v ? Number(v) : null })} /></Table.Td>}
              <Table.Td><Switch checked={i.is_active} onChange={(e) => upd(i.id, { is_active: e.currentTarget.checked })} /></Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      <Button variant="subtle" size="xs" onClick={onChanged} w="fit-content">Обновить</Button>
    </Stack>
  );
}
