// Карточка проекта: общие поля + список версий МП
import { Anchor, Button, Group, Paper, SimpleGrid, Stack, Table, Title, Text, ActionIcon, Breadcrumbs } from "@mantine/core";
import { modals } from "@mantine/modals";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { IconCopy, IconPlus, IconTrash } from "@tabler/icons-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { fmtDate, fmtMoney } from "../format";
import { useDicts } from "../hooks";
import { DateField, DictSelect, TextField } from "../components/fields";
import StatusBadge from "../components/StatusBadge";

export function ProjectFields({ project, onSaved }: { project: any; onSaved: () => void }) {
  const { data: dicts } = useDicts();
  const save = async (field: string, value: any) => { await api.patch(`/api/projects/${project.id}`, { [field]: value }); onSaved(); };
  return (
    <SimpleGrid cols={{ base: 1, md: 3 }}>
      <TextField label="Название проекта" value={project.name} onSave={(v) => v && save("name", v)} />
      <TextField label="Заказчик" description="Кто заказал МП" value={project.customer} onSave={(v) => save("customer", v)} />
      <DictSelect label="Источник субсидии" value={project.subsidy_source_id} items={dicts?.subsidy_source ?? []} onSave={(v) => save("subsidy_source_id", v)} />
      <DateField label="Проект: с" value={project.project_start} onSave={(v) => save("project_start", v)} />
      <DateField label="Проект: по" description="Однодневный проект — та же дата" value={project.project_end} onSave={(v) => save("project_end", v)} />
      <div />
      <TextField label="ЦА" multiline value={project.target_audience} onSave={(v) => save("target_audience", v)} />
      <TextField label="ЛОМы" multiline value={project.loms} onSave={(v) => save("loms", v)} />
      <TextField label="Описание проекта" multiline value={project.description} onSave={(v) => save("description", v)} />
    </SimpleGrid>
  );
}

export default function ProjectPage() {
  const { id } = useParams();
  const qc = useQueryClient();
  const nav = useNavigate();
  const { data: p, refetch } = useQuery<any>({ queryKey: ["project", id], queryFn: () => api.get(`/api/projects/${id}`) });
  if (!p) return null;
  const refresh = () => { refetch(); qc.invalidateQueries({ queryKey: ["projects"] }); };
  const newVersion = async () => { const r = await api.post(`/api/projects/${id}/versions`, { label: "Новая версия" }); nav(`/versions/${r.id}`); };
  const copy = async (v: any) => { const r = await api.post(`/api/versions/${v.id}/copy`, {}); nav(`/versions/${r.id}`); };
  const remove = (v: any) => modals.openConfirmModal({
    title: "Удалить версию?", children: <Text size="sm">Версия «{v.label}» будет удалена без возможности восстановления.</Text>,
    confirmProps: { color: "red" }, onConfirm: async () => { await api.del(`/api/versions/${v.id}`); refresh(); },
  });
  const removeProject = () => modals.openConfirmModal({
    title: "Удалить проект?", children: <Text size="sm">Проект «{p.name}» и все его черновики будут удалены.</Text>,
    confirmProps: { color: "red" }, onConfirm: async () => { await api.del(`/api/projects/${id}`); qc.invalidateQueries({ queryKey: ["projects"] }); nav("/"); },
  });
  return (
    <Stack>
      <Breadcrumbs><Anchor component={Link} to="/">Медиапланы</Anchor><Text>{p.name}</Text></Breadcrumbs>
      <Group justify="space-between">
        <Title order={2}>{p.name}</Title>
        <Button variant="subtle" color="red" leftSection={<IconTrash size={16} />} onClick={removeProject}>Удалить проект</Button>
      </Group>
      <Paper withBorder p="md"><ProjectFields project={p} onSaved={refresh} /></Paper>
      <Group justify="space-between">
        <Title order={4}>Версии МП</Title>
        <Button leftSection={<IconPlus size={16} />} variant="light" onClick={newVersion}>Пустая версия</Button>
      </Group>
      <Table withTableBorder highlightOnHover>
        <Table.Thead><Table.Tr><Table.Th>Версия</Table.Th><Table.Th>Статус</Table.Th><Table.Th>Продвижение</Table.Th>
          <Table.Th className="num">Маркетинг</Table.Th><Table.Th className="num">Общий бюджет</Table.Th><Table.Th /></Table.Tr></Table.Thead>
        <Table.Tbody>
          {p.versions.map((v: any) => (
            <Table.Tr key={v.id}>
              <Table.Td><Anchor component={Link} to={`/versions/${v.id}`}>{v.label}</Anchor></Table.Td>
              <Table.Td><StatusBadge status={v.status} /></Table.Td>
              <Table.Td>{fmtDate(v.promo_start)} — {fmtDate(v.promo_end)}</Table.Td>
              <Table.Td className="num">{fmtMoney(v.budget.marketing)}</Table.Td>
              <Table.Td className="num">{fmtMoney(v.budget.total)}</Table.Td>
              <Table.Td>
                <Group gap={4} justify="flex-end">
                  <ActionIcon variant="subtle" title="Копировать в новую версию" onClick={() => copy(v)}><IconCopy size={16} /></ActionIcon>
                  {v.status !== "approved" && <ActionIcon variant="subtle" color="red" title="Удалить" onClick={() => remove(v)}><IconTrash size={16} /></ActionIcon>}
                </Group>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Stack>
  );
}
