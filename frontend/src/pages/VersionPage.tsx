// Редактор версии МП: шапка, разделы/блоки/строки, месяцы и касса, Карточка ПК.
import { useState } from "react";
import {
  Alert, Anchor, Badge, Breadcrumbs, Button, Card, Group, Menu, Modal, Paper, Select, SimpleGrid, Stack, Switch,
  Tabs, Text, TextInput, Title,
} from "@mantine/core";
import { modals } from "@mantine/modals";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  IconArchive, IconCheck, IconChevronDown, IconCopy, IconFileTypePdf, IconFileSpreadsheet, IconPlus, IconPrinter, IconScale, IconTrash,
} from "@tabler/icons-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { fmtInt, fmtMoney } from "../format";
import { useDicts, useMeta } from "../hooks";
import { DateField, NumField, TextField } from "../components/fields";
import BlockGrid from "../components/BlockGrid";
import MonthsTab from "../components/MonthsTab";
import KpiTab from "../components/KpiTab";
import CompareDrawer from "../components/CompareDrawer";
import PrSplitsModal from "../components/PrSplitsModal";
import StatusBadge from "../components/StatusBadge";
import { ProjectFields } from "./ProjectPage";

// Канал по умолчанию для новой строки раздела
const DEFAULT_CHANNEL: Record<string, string> = { PAID: "VK", TV: "TV (Дистрибуция)", PR: "PR", OUTDOOR: "Наружная реклама", BLOGGERS: "Блогеры" };
const DEFAULT_FORMAT: Record<string, string> = { TV: "TV", PR: "PR" };

export default function VersionPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { data: meta } = useMeta();
  const { data: dicts } = useDicts();
  const { data: v, refetch } = useQuery<any>({ queryKey: ["version", id], queryFn: () => api.get(`/api/versions/${id}`) });
  const [blockModal, setBlockModal] = useState<string | null>(null);
  const [splitsRow, setSplitsRow] = useState<any>(null);
  const [compareOpen, setCompareOpen] = useState(false);
  const [paper, setPaper] = useState("A4");
  const [orientation, setOrientation] = useState("landscape");

  if (!v || !meta || !dicts) return null;
  const readOnly = v.status !== "draft";
  const c = v.calc;
  const changed = () => { refetch(); qc.invalidateQueries({ queryKey: ["projects"] }); };
  const saveV = async (field: string, value: any) => { await api.patch(`/api/versions/${id}`, { [field]: value }); changed(); };

  const approve = () => modals.openConfirmModal({
    title: "Утвердить версию?",
    children: <Text size="sm">После утверждения версия станет только для чтения, а за ней закрепится набор коэффициентов «{c.coef_set?.title}». Для изменений нужно будет сделать копию.</Text>,
    onConfirm: async () => { await api.post(`/api/versions/${id}/approve`); changed(); },
  });
  const archive = () => modals.openConfirmModal({
    title: "Перевести в архив?", children: <Text size="sm">Версия станет только для чтения.</Text>,
    onConfirm: async () => { await api.post(`/api/versions/${id}/archive`); changed(); },
  });
  const copy = async () => { const r = await api.post(`/api/versions/${id}/copy`, {}); nav(`/versions/${r.id}`); };
  const exportUrl = (kind: string) => `/api/versions/${id}/${kind}?paper=${paper}&orientation=${orientation}`;

  const addRow = async (block: any) => {
    const ch = (dicts.channel ?? []).find((x) => x.name === DEFAULT_CHANNEL[block.section]);
    const fm = (dicts.format ?? []).find((x) => x.name === DEFAULT_FORMAT[block.section]);
    await api.post(`/api/blocks/${block.id}/rows`, { channel_id: ch?.id ?? null, format_id: fm?.id ?? null });
    changed();
  };
  const deleteBlock = (block: any) => modals.openConfirmModal({
    title: "Удалить блок?", children: <Text size="sm">Блок «{block.title}» и все его строки будут удалены.</Text>,
    confirmProps: { color: "red" }, onConfirm: async () => { await api.del(`/api/blocks/${block.id}`); changed(); },
  });

  const sectionsPresent = meta.sections.filter((s) => v.blocks.some((b: any) => b.section === s.code));
  const sectionsMissing = meta.sections.filter((s) => !v.blocks.some((b: any) => b.section === s.code));

  return (
    <Stack gap="sm">
      <Breadcrumbs>
        <Anchor component={Link} to="/">Медиапланы</Anchor>
        <Anchor component={Link} to={`/projects/${v.project.id}`}>{v.project.name}</Anchor>
        <Text>{v.label}</Text>
      </Breadcrumbs>

      <Group justify="space-between" align="flex-start">
        <Group>
          <Title order={2}>{v.project.name}</Title>
          <Text size="lg" c="dimmed">версия «{v.label}»</Text>
          <StatusBadge status={v.status} />
        </Group>
        <Group gap="xs">
          <Button variant="default" leftSection={<IconScale size={16} />} onClick={() => setCompareOpen(true)}>Сравнить коэффициенты</Button>
          <Menu>
            <Menu.Target><Button variant="default" leftSection={<IconPrinter size={16} />} rightSection={<IconChevronDown size={14} />}>Печать / экспорт</Button></Menu.Target>
            <Menu.Dropdown>
              <Group p="xs" gap="xs">
                <Select size="xs" w={80} data={["A4", "A3"]} value={paper} onChange={(x) => setPaper(x ?? "A4")} comboboxProps={{ withinPortal: false }} />
                <Select size="xs" w={120} data={[{ value: "landscape", label: "альбомная" }, { value: "portrait", label: "книжная" }]}
                  value={orientation} onChange={(x) => setOrientation(x ?? "landscape")} comboboxProps={{ withinPortal: false }} />
              </Group>
              <Menu.Item leftSection={<IconPrinter size={16} />} component="a" href={exportUrl("print")} target="_blank">Печатная форма</Menu.Item>
              <Menu.Item leftSection={<IconFileTypePdf size={16} />} component="a" href={exportUrl("pdf")}>Скачать PDF</Menu.Item>
              <Menu.Item leftSection={<IconFileSpreadsheet size={16} />} component="a" href={exportUrl("xlsx")}>Скачать Excel</Menu.Item>
            </Menu.Dropdown>
          </Menu>
          <Button variant="default" leftSection={<IconCopy size={16} />} onClick={copy}>Копия</Button>
          {v.status !== "archived" && <Button variant="default" leftSection={<IconArchive size={16} />} onClick={archive}>В архив</Button>}
          {v.status === "draft" && <Button color="green" leftSection={<IconCheck size={16} />} onClick={approve}>Утвердить</Button>}
        </Group>
      </Group>

      {readOnly && (
        <Alert color="gray" py="xs">
          Версия {v.status === "approved" ? "утверждена" : "в архиве"} и доступна только для чтения. Коэффициенты зафиксированы: «{c.coef_set?.title}». Для изменений сделайте копию.
        </Alert>
      )}

      <SimpleGrid cols={{ base: 2, md: 5 }}>
        <Card withBorder padding="sm">
          <NumField label="Бюджет проекта, ₽" value={v.budget_project} disabled={readOnly} onSave={(x) => saveV("budget_project", x ?? 0)} />
        </Card>
        <Stat label="Бюджет маркетинг" value={fmtMoney(c.budget.marketing)} hint="сумма бюджетов строк, кроме наружки" />
        <Stat label="Бюджет наружка" value={fmtMoney(c.budget.outdoor)} />
        <Stat label="Общий бюджет" value={fmtMoney(c.budget.total)} strong />
        <Stat label="Коэффициенты" value={c.coef_set?.title ?? "—"} hint={readOnly ? "зафиксированы" : "действующий набор"} />
      </SimpleGrid>

      {c.issues.length > 0 && (
        <Alert color="orange" title="Замечания расчёта" py="xs">
          {c.issues.slice(0, 8).map((i: string, k: number) => <div key={k}>• {i}</div>)}
          {c.issues.length > 8 && <div>… и ещё {c.issues.length - 8}</div>}
        </Alert>
      )}

      <Tabs defaultValue="rows" keepMounted={false}>
        <Tabs.List>
          <Tabs.Tab value="rows">Строки МП</Tabs.Tab>
          <Tabs.Tab value="months">По месяцам и касса</Tabs.Tab>
          <Tabs.Tab value="kpi">Карточка ПК</Tabs.Tab>
          <Tabs.Tab value="settings">Параметры версии</Tabs.Tab>
          <Tabs.Tab value="project">Проект</Tabs.Tab>
        </Tabs.List>

        <Tabs.Panel value="rows" pt="sm">
          <Stack>
            {sectionsPresent.map((s) => {
              const st = c.sections[s.code]?.total ?? {};
              return (
                <Paper key={s.code} withBorder p="sm">
                  <Group justify="space-between" mb="xs">
                    <Title order={4} className="section-title">{s.name}</Title>
                    <Group gap="lg">
                      <Text size="sm">Бюджет: <b>{fmtMoney(st.budget)}</b></Text>
                      <Text size="sm">МО: <b>{fmtInt(st.reach)}</b></Text>
                      <Text size="sm">Активные: <b>{fmtInt(st.active)}</b></Text>
                      {!readOnly && <Button size="xs" variant="light" leftSection={<IconPlus size={14} />} onClick={() => setBlockModal(s.code)}>Блок</Button>}
                    </Group>
                  </Group>
                  <Stack gap="md">
                    {v.blocks.filter((b: any) => b.section === s.code).map((b: any) => (
                      <div key={b.id}>
                        <Group justify="space-between" mb={4}>
                          <Text fw={600}>{b.title}</Text>
                          {!readOnly && (
                            <Group gap="xs">
                              <Button size="compact-xs" variant="subtle" leftSection={<IconPlus size={12} />} onClick={() => addRow(b)}>Строка</Button>
                              <Button size="compact-xs" variant="subtle" color="red" leftSection={<IconTrash size={12} />} onClick={() => deleteBlock(b)}>Блок</Button>
                            </Group>
                          )}
                        </Group>
                        <BlockGrid block={b} calcBlock={c.blocks.find((x: any) => x.id === b.id)} months={c.months} meta={meta} dicts={dicts}
                          readOnly={readOnly} onChanged={changed} onRowAction={(_, row) => setSplitsRow(row)} />
                      </div>
                    ))}
                  </Stack>
                </Paper>
              );
            })}
            {!readOnly && (
              <Group>
                <Text size="sm" c="dimmed">Добавить раздел:</Text>
                {sectionsMissing.map((s) => (
                  <Button key={s.code} size="xs" variant="default" leftSection={<IconPlus size={14} />} onClick={() => setBlockModal(s.code)}>{s.name}</Button>
                ))}
              </Group>
            )}
            <TotalsCard calc={c} />
            <Text size="xs" c="dimmed">Белые ячейки — ввод, серые — расчёт, жёлтые — расчёт, перезаписанный вручную (очистите ячейку, чтобы вернуть расчёт). Строки с красной рамкой — не хватает данных, наведите курсор.</Text>
          </Stack>
        </Tabs.Panel>

        <Tabs.Panel value="months" pt="sm"><MonthsTab version={v} calc={c} readOnly={readOnly} onChanged={changed} /></Tabs.Panel>
        <Tabs.Panel value="kpi" pt="sm"><KpiTab version={v} calc={c} readOnly={readOnly} onChanged={changed} /></Tabs.Panel>

        <Tabs.Panel value="settings" pt="sm">
          <Paper withBorder p="md">
            <SimpleGrid cols={{ base: 1, md: 3 }}>
              <TextField label="Название версии" description="Например: Валид, 100 млн" value={v.label} onSave={(x) => x && saveV("label", x)} />
              <DateField label="Продвижение: с" value={v.promo_start} disabled={readOnly} onSave={(x) => saveV("promo_start", x)} />
              <DateField label="Продвижение: по" value={v.promo_end} disabled={readOnly} onSave={(x) => saveV("promo_end", x)} />
              <DateField label="Первый месяц сетки" month description="Сетка всегда 12 месяцев" value={v.grid_start} disabled={readOnly} onSave={(x) => x && saveV("grid_start", x)} />
              <NumField label="Сдвиг кассы, мес." description="Касса = месяц расхода + сдвиг" value={v.cash_shift} max={24} disabled={readOnly} onSave={(x) => saveV("cash_shift", x ?? 0)} />
              <Switch mt="xl" label="Учитывать условные строки в итогах" checked={v.include_conditional} disabled={readOnly}
                onChange={(e) => saveV("include_conditional", e.currentTarget.checked)} />
              <TextField label="Комментарий" multiline value={v.comment} onSave={(x) => saveV("comment", x)} />
            </SimpleGrid>
          </Paper>
        </Tabs.Panel>

        <Tabs.Panel value="project" pt="sm">
          <Paper withBorder p="md"><ProjectFields project={v.project} onSaved={changed} /></Paper>
        </Tabs.Panel>
      </Tabs>

      <AddBlockModal section={blockModal} versionId={v.id} dicts={dicts} meta={meta} onClose={() => setBlockModal(null)} onDone={changed} />
      <PrSplitsModal row={splitsRow} dicts={dicts} readOnly={readOnly} onClose={() => setSplitsRow(null)} onChanged={changed} />
      <CompareDrawer version={v} opened={compareOpen} onClose={() => setCompareOpen(false)} />
    </Stack>
  );
}

function Stat({ label, value, hint, strong }: { label: string; value: string; hint?: string; strong?: boolean }) {
  return (
    <Card withBorder padding="sm">
      <Text size="sm" c="dimmed">{label}</Text>
      <Text fw={strong ? 800 : 600} size="lg">{value}</Text>
      {hint && <Text size="xs" c="dimmed">{hint}</Text>}
    </Card>
  );
}

function TotalsCard({ calc }: { calc: any }) {
  const rows: [string, any, boolean?][] = [
    ["ИТОГО Digital", calc.totals.digital], ["ИТОГО Другие каналы", calc.totals.other],
    ["ОБЩИЙ ИТОГ", calc.totals.all, true], ["в т.ч. вертикальные видео (Digital)", calc.totals.vertical_digital],
  ];
  const cols: [string, string][] = [["budget", "Бюджет"], ["reach", "Медиаохват"], ["views", "Просмотры"], ["subsidized", "Субсидийные"], ["active", "Активные"], ["views50", "Просмотры 50%+"]];
  return (
    <Paper withBorder p="sm">
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 14 }}>
        <thead><tr><th style={{ textAlign: "left" }}>Итоги</th>{cols.map(([k, l]) => <th key={k} className="num">{l}</th>)}</tr></thead>
        <tbody>
          {rows.map(([l, t, strong]) => (
            <tr key={l} style={{ fontWeight: strong ? 700 : 400, borderTop: "1px solid var(--mantine-color-default-border)" }}>
              <td>{l}</td>{cols.map(([k]) => <td key={k} className="num">{fmtInt(t[k])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </Paper>
  );
}

function AddBlockModal({ section, versionId, dicts, meta, onClose, onDone }: any) {
  const [aud, setAud] = useState<string | null>(null);
  const [ct, setCt] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  if (!section) return null;
  const sName = meta.sections.find((s: any) => s.code === section)?.name;
  const opts = (kind: string) => (dicts[kind] ?? []).filter((x: any) => x.is_active).map((x: any) => ({ value: String(x.id), label: x.name }));
  const create = async () => {
    await api.post(`/api/versions/${versionId}/blocks`, {
      section, audience_id: aud ? Number(aud) : null, content_type_id: ct ? Number(ct) : null, title: title || null,
    });
    setAud(null); setCt(null); setTitle("");
    onDone(); onClose();
  };
  return (
    <Modal opened onClose={onClose} title={<>Новый блок: <Badge variant="light">{sName}</Badge></>}>
      <Stack>
        <Select label="Аудитория" data={opts("audience")} value={aud} onChange={setAud} searchable clearable />
        <Select label="Тип контента" description="Необязательно: лекция, подкаст…" data={opts("content_type")} value={ct} onChange={setCt} searchable clearable />
        <TextInput label="Название блока" description="Пусто — «Аудитория — тип контента»" value={title} onChange={(e) => setTitle(e.currentTarget.value)} />
        <Button onClick={create}>Добавить</Button>
      </Stack>
    </Modal>
  );
}
