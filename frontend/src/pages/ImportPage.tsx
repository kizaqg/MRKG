// Импорт прошлых МП: загрузка файла, история импортов, шаблоны сопоставления
import { useState } from "react";
import { ActionIcon, Anchor, Badge, Button, FileInput, Group, Paper, Select, Stack, Table, Tabs, Text, Title } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { useQuery } from "@tanstack/react-query";
import { IconFileImport, IconTrash, IconUpload } from "@tabler/icons-react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { TextField } from "../components/fields";

export default function ImportPage() {
  const nav = useNavigate();
  const [file, setFile] = useState<File | null>(null);
  const [tpl, setTpl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { data: jobs = [], refetch } = useQuery<any[]>({ queryKey: ["imports"], queryFn: () => api.get("/api/imports") });
  const { data: templates = [], refetch: refetchTpl } = useQuery<any[]>({ queryKey: ["import-templates"], queryFn: () => api.get("/api/import-templates") });
  const { data: formats = [] } = useQuery<string[]>({ queryKey: ["import-formats"], queryFn: () => api.get("/api/import-formats") });

  const upload = async () => {
    if (!file) return;
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (tpl) fd.append("template_id", tpl);
      const res = await fetch("/api/imports", { method: "POST", body: fd });
      const j = await res.json();
      if (!res.ok) throw new Error(j.detail ?? `Ошибка ${res.status}`);
      nav(`/import/${j.job.id}`);
    } catch (e: any) {
      notifications.show({ color: "red", title: "Файл не загружен", message: e.message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Stack>
      <Title order={2}>Импорт МП из файла</Title>
      <Paper withBorder p="md">
        <Group align="flex-end">
          <FileInput label="Файл медиаплана" placeholder="Выберите файл" w={380} value={file} onChange={setFile}
            accept={formats.join(",")} leftSection={<IconUpload size={16} />} clearable
            description={`Форматы: ${formats.join(", ")}. PDF — сначала сохраните таблицу в Excel.`} />
          <Select label="Шаблон сопоставления" placeholder="Автоопределение" w={280} clearable value={tpl} onChange={setTpl}
            data={templates.map((t) => ({ value: String(t.id), label: t.name }))} />
          <Button leftSection={<IconFileImport size={16} />} disabled={!file} loading={busy} onClick={upload}>Разобрать файл</Button>
        </Group>
        <Text size="sm" c="dimmed" mt="sm">
          Программа найдёт таблицу размещений, шапку МП и помесячную раскладку. Дальше вы проверите сопоставление колонок и строки,
          и МП сохранится как черновик. В исходном файле ничего не меняется.
        </Text>
      </Paper>

      <Tabs defaultValue="history">
        <Tabs.List>
          <Tabs.Tab value="history">История импорта</Tabs.Tab>
          <Tabs.Tab value="templates">Шаблоны сопоставления <Text span size="xs" c="dimmed">{templates.length}</Text></Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="history" pt="sm">
          <Table withTableBorder striped>
            <Table.Thead><Table.Tr><Table.Th>Файл</Table.Th><Table.Th>Дата</Table.Th><Table.Th>Статус</Table.Th><Table.Th>Результат</Table.Th><Table.Th /></Table.Tr></Table.Thead>
            <Table.Tbody>
              {jobs.map((j) => (
                <Table.Tr key={j.id}>
                  <Table.Td><Anchor component={Link} to={`/import/${j.id}`}>{j.filename}</Anchor></Table.Td>
                  <Table.Td>{new Date(j.created_at + "Z").toLocaleString("ru-RU")}</Table.Td>
                  <Table.Td>{j.status === "done" ? <Badge color="green" variant="light">Сохранён</Badge> : <Badge variant="light">Не завершён</Badge>}</Table.Td>
                  <Table.Td>{j.report ? <>
                    <Anchor component={Link} to={`/versions/${j.report.version_id}`}>{j.report.project} — {j.report.version_label}</Anchor>
                    <Text span size="sm" c="dimmed"> · строк {j.report.loaded.length}, пропущено {j.report.skipped.length}</Text></> : "—"}</Table.Td>
                  <Table.Td>
                    <ActionIcon variant="subtle" color="red" title="Удалить запись (МП не удаляется)"
                      onClick={async () => { await api.del(`/api/imports/${j.id}`); refetch(); }}><IconTrash size={16} /></ActionIcon>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          {!jobs.length && <Text c="dimmed" size="sm">Импортов ещё не было</Text>}
        </Tabs.Panel>
        <Tabs.Panel value="templates" pt="sm">
          <Text size="sm" c="dimmed" mb="sm">Шаблон хранит, какой заголовок колонки файла какому полю МП соответствует. Сохраняется на последнем шаге мастера.
            Новый вид выгрузки — новый шаблон, без изменения программы.</Text>
          <Table withTableBorder>
            <Table.Thead><Table.Tr><Table.Th>Название</Table.Th><Table.Th>Лист</Table.Th><Table.Th>Колонок</Table.Th><Table.Th /></Table.Tr></Table.Thead>
            <Table.Tbody>
              {templates.map((t) => (
                <Table.Tr key={t.id}>
                  <Table.Td><TextField label="" value={t.name} onSave={async (v) => { if (v) { await api.patch(`/api/import-templates/${t.id}`, { name: v }); refetchTpl(); } }} /></Table.Td>
                  <Table.Td>{t.config.sheet ?? "—"}</Table.Td>
                  <Table.Td>{Object.values(t.config.header_map ?? {}).filter(Boolean).length}</Table.Td>
                  <Table.Td><ActionIcon variant="subtle" color="red" onClick={async () => { await api.del(`/api/import-templates/${t.id}`); refetchTpl(); }}><IconTrash size={16} /></ActionIcon></Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Tabs.Panel>
      </Tabs>
    </Stack>
  );
}
