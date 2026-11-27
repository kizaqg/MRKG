// Список МП: проекты и их версии
import { useState } from "react";
import { Button, Group, Modal, Stack, Table, TextInput, Title, Text, Anchor, SegmentedControl } from "@mantine/core";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { IconPlus } from "@tabler/icons-react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { fmtDate, fmtMoney } from "../format";
import StatusBadge from "../components/StatusBadge";

export default function ProjectsPage() {
  const { data = [] } = useQuery<any[]>({ queryKey: ["projects"], queryFn: () => api.get("/api/projects") });
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("all");
  const filtered = data
    .filter((p) => !q || (p.name + " " + (p.customer ?? "")).toLowerCase().includes(q.toLowerCase()))
    .map((p) => ({ ...p, versions: p.versions.filter((v: any) => status === "all" || v.status === status) }))
    .filter((p) => status === "all" || p.versions.length);
  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Медиапланы</Title>
        <Button leftSection={<IconPlus size={16} />} onClick={() => setOpen(true)}>Новый проект</Button>
      </Group>
      <Group>
        <TextInput placeholder="Поиск по проекту или заказчику" value={q} onChange={(e) => setQ(e.currentTarget.value)} w={320} />
        <SegmentedControl value={status} onChange={setStatus}
          data={[{ value: "all", label: "Все" }, { value: "draft", label: "Черновики" }, { value: "approved", label: "Утверждённые" }, { value: "archived", label: "Архив" }]} />
      </Group>
      <Table striped highlightOnHover withTableBorder>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Проект</Table.Th><Table.Th>Заказчик</Table.Th><Table.Th>Версия</Table.Th><Table.Th>Статус</Table.Th>
            <Table.Th>Продвижение</Table.Th><Table.Th className="num">Маркетинг</Table.Th><Table.Th className="num">Общий бюджет</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {filtered.map((p) =>
            (p.versions.length ? p.versions : [null]).map((v: any, i: number) => (
              <Table.Tr key={`${p.id}-${v?.id ?? 0}`}>
                <Table.Td>{i === 0 && <Anchor component={Link} to={`/projects/${p.id}`} fw={600}>{p.name}</Anchor>}</Table.Td>
                <Table.Td>{i === 0 && (p.customer ?? "")}</Table.Td>
                <Table.Td>{v && <Anchor component={Link} to={`/versions/${v.id}`}>{v.label}</Anchor>}</Table.Td>
                <Table.Td>{v && <StatusBadge status={v.status} />}</Table.Td>
                <Table.Td>{v && `${fmtDate(v.promo_start)} — ${fmtDate(v.promo_end)}`}</Table.Td>
                <Table.Td className="num">{v && fmtMoney(v.budget.marketing)}</Table.Td>
                <Table.Td className="num">{v && fmtMoney(v.budget.total)}</Table.Td>
              </Table.Tr>
            ))
          )}
        </Table.Tbody>
      </Table>
      {!filtered.length && <Text c="dimmed">Нет медиапланов</Text>}
      <NewProjectModal opened={open} onClose={() => setOpen(false)} />
    </Stack>
  );
}

function NewProjectModal({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const [name, setName] = useState("");
  const [customer, setCustomer] = useState("");
  const [start, setStart] = useState("");
  const qc = useQueryClient();
  const nav = useNavigate();
  const create = async () => {
    const p = await api.post("/api/projects", { name, customer: customer || null, project_start: start || null });
    qc.invalidateQueries({ queryKey: ["projects"] });
    onClose();
    nav(`/versions/${p.versions[0].id}`);
  };
  return (
    <Modal opened={opened} onClose={onClose} title="Новый проект">
      <Stack>
        <TextInput label="Название проекта" required value={name} onChange={(e) => setName(e.currentTarget.value)} />
        <TextInput label="Заказчик" description="Кто заказал МП" value={customer} onChange={(e) => setCustomer(e.currentTarget.value)} />
        <TextInput label="Плановая дата старта проекта" type="date" value={start} onChange={(e) => setStart(e.currentTarget.value)} />
        <Button disabled={!name.trim()} onClick={create}>Создать и открыть черновик МП</Button>
      </Stack>
    </Modal>
  );
}
