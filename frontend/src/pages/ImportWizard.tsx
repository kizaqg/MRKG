// Мастер импорта: 1) структура и колонки → 2) проверка строк → 3) сохранение → отчёт
import { useEffect, useState } from "react";
import {
  Alert, Anchor, Badge, Breadcrumbs, Button, Checkbox, Group, NumberInput, Paper, Radio, ScrollArea, Select, SimpleGrid,
  Stack, Stepper, Switch, Table, Text, TextInput, Textarea, Title,
} from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { IconCheck, IconX } from "@tabler/icons-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { fmtDate, fmtInt, fmtMoney, fmtNum } from "../format";
import { useMeta } from "../hooks";

const KIND: Record<string, { label: string; color: string }> = {
  data: { label: "строка МП", color: "indigo" }, total: { label: "итог", color: "gray" }, header: { label: "заголовок", color: "gray" },
  title: { label: "раздел", color: "gray" }, empty: { label: "пропуск", color: "gray" },
};

export default function ImportWizard() {
  const { id } = useParams();
  const nav = useNavigate();
  const { data: meta } = useMeta();
  const { data, refetch } = useQuery<any>({ queryKey: ["import", id], queryFn: () => api.get(`/api/imports/${id}`) });
  const [step, setStep] = useState(0);
  const [an, setAn] = useState<any>(null);
  useEffect(() => { if (data?.analysis) setAn(data.analysis); }, [data]);
  if (!data || !meta) return null;
  const job = data.job;
  if (job.status === "done") return <ImportReport report={job.report} filename={job.filename} />;
  if (!an) return null;

  const patch = async (body: any) => { const r = await api.patch(`/api/imports/${id}`, body); setAn(r.analysis); };
  const sectionName = Object.fromEntries(meta.sections.map((s) => [s.code, s.name]));
  const schemeName = Object.fromEntries(meta.schemes.map((s) => [s.code, s.name]));

  return (
    <Stack>
      <Breadcrumbs><Anchor component={Link} to="/import">Импорт</Anchor><Text>{job.filename}</Text></Breadcrumbs>
      <Title order={2}>Импорт: {job.filename}</Title>
      {an.error ? (
        <Stack>
          <Alert color="red" title="Не удалось распознать таблицу">{an.error}</Alert>
          {an.sheets?.length > 1 && <Select label="Попробовать другой лист" data={an.sheets} onChange={(v) => v && patch({ sheet: v })} w={320} />}
        </Stack>
      ) : (
        <Stepper active={step} onStepClick={setStep} allowNextStepsSelect>
          <Stepper.Step label="Структура и колонки" description="что где лежит в файле">
            <StructureStep an={an} patch={patch} />
          </Stepper.Step>
          <Stepper.Step label="Проверка строк" description="что загрузится">
            <RowsStep an={an} patch={patch} sectionName={sectionName} schemeName={schemeName} sections={meta.sections} />
          </Stepper.Step>
          <Stepper.Step label="Сохранение" description="куда и как">
            <SaveStep an={an} jobId={job.id} onDone={() => refetch()} />
          </Stepper.Step>
        </Stepper>
      )}
      {!an.error && (
        <Group justify="space-between">
          <Button variant="default" disabled={step === 0} onClick={() => setStep((s) => s - 1)}>Назад</Button>
          {step < 2 && <Button onClick={() => setStep((s) => s + 1)}>Далее</Button>}
        </Group>
      )}
      <Button variant="subtle" w="fit-content" onClick={() => nav("/import")}>← К списку импортов</Button>
    </Stack>
  );
}

// --- Шаг 1 ----------------------------------------------------------------------

function StructureStep({ an, patch }: { an: any; patch: (b: any) => Promise<void> }) {
  const h = an.header;
  const fieldOptions = [{ value: "", label: "— не загружать —" }, ...Object.entries(an.field_names).map(([k, v]) => ({ value: k, label: v as string }))];
  const setH = (k: string, v: any) => patch({ header: { [k]: v } });
  const mo = an.months ?? {};
  return (
    <Stack mt="md">
      <Group>
        {an.sheets.length > 1 && <Select label="Лист" data={an.sheets} value={an.sheet} onChange={(v) => v && patch({ sheet: v })} w={260} />}
        <Text size="sm" c="dimmed">Таблица размещений начинается со строки {an.header_rows[0]}; строки заголовков: {an.header_rows.join(", ")}.</Text>
      </Group>
      <Paper withBorder p="md">
        <Title order={5} mb="xs">Шапка МП (найдено в файле — можно поправить)</Title>
        <SimpleGrid cols={{ base: 1, md: 3 }}>
          <TextInput label="Название проекта" defaultValue={h.name ?? ""} onBlur={(e) => setH("name", e.currentTarget.value)} />
          <TextInput label="Заказчик" defaultValue={h.customer ?? ""} onBlur={(e) => setH("customer", e.currentTarget.value || null)} />
          <TextInput label="Источник субсидии" defaultValue={h.subsidy_source ?? ""} onBlur={(e) => setH("subsidy_source", e.currentTarget.value || null)} />
          <NumberInput label="Бюджет проекта, ₽" thousandSeparator=" " defaultValue={h.budget_project ?? ""} onBlur={(e) => setH("budget_project", Number(e.currentTarget.value.replace(/\s/g, "")) || 0)} />
          <TextInput label="Проект: с" type="date" defaultValue={h.project_start ?? ""} onBlur={(e) => setH("project_start", e.currentTarget.value || null)}
            description={h.project_period_raw ? `в файле: ${h.project_period_raw}` : undefined} />
          <TextInput label="Проект: по" type="date" defaultValue={h.project_end ?? ""} onBlur={(e) => setH("project_end", e.currentTarget.value || null)} />
          <Textarea label="ЦА" autosize maxRows={4} defaultValue={h.target_audience ?? ""} onBlur={(e) => setH("target_audience", e.currentTarget.value || null)} />
          <Textarea label="ЛОМы" autosize maxRows={4} defaultValue={h.loms ?? ""} onBlur={(e) => setH("loms", e.currentTarget.value || null)} />
          <Textarea label="Описание" autosize maxRows={4} defaultValue={h.description ?? ""} onBlur={(e) => setH("description", e.currentTarget.value || null)} />
        </SimpleGrid>
        <Text size="sm" mt="sm">
          Сетка: с <b>{fmtDate(mo.grid_start)}</b>, продвижение {fmtDate(mo.promo_start)} — {fmtDate(mo.promo_end)}. % по месяцам:{" "}
          {(mo.shares ?? []).map((x: number, i: number) => (x ? <Badge key={i} variant="light" mr={4}>{i + 1}-й мес.: {fmtNum(x)}%</Badge> : null))}
          {!mo.labels?.length && <Text span c="orange"> раскладка по месяцам в файле не найдена — задайте её в МП после импорта</Text>}
        </Text>
      </Paper>
      <Paper withBorder p="md">
        <Title order={5} mb="xs">Колонки таблицы → поля МП</Title>
        <Text size="sm" c="dimmed" mb="sm">Сопоставление определено по заголовкам. Если что-то не так — выберите поле вручную. Помесячные колонки и итоги программа считает сама.</Text>
        <Table withTableBorder fz="sm">
          <Table.Thead><Table.Tr><Table.Th w={60}>Кол.</Table.Th><Table.Th>Заголовок в файле</Table.Th><Table.Th>Примеры значений</Table.Th><Table.Th w={240}>Поле МП</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>
            {an.columns.map((c: any) => (
              <Table.Tr key={c.index} style={{ opacity: c.field ? 1 : 0.55 }}>
                <Table.Td>{c.letter}</Table.Td><Table.Td>{c.header}</Table.Td>
                <Table.Td><Text size="xs" c="dimmed">{c.samples.map((x: any) => (typeof x === "number" ? fmtNum(x) : x)).join(" · ")}</Text></Table.Td>
                <Table.Td><Select size="xs" data={fieldOptions} value={c.field ?? ""} allowDeselect={false}
                  onChange={(v) => patch({ column_fields: { [String(c.index)]: v ?? "" } })} /></Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Paper>
    </Stack>
  );
}

// --- Шаг 2 ----------------------------------------------------------------------

function RowsStep({ an, patch, sectionName, schemeName, sections }: any) {
  const [showSkipped, setShowSkipped] = useState(false);
  const rows = an.rows.filter((r: any) => showSkipped || r.kind === "data");
  const p = an.preview;
  const blockTitle = Object.fromEntries(an.blocks.map((b: any) => [b.key, b.title]));
  return (
    <Stack mt="md">
      <PreviewTotals preview={p} />
      <Group justify="space-between">
        <Text size="sm">Загрузится строк: <b>{p.rows_included}</b> из {an.rows.filter((r: any) => r.kind === "data").length}. Пропущено служебных строк: {an.rows.filter((r: any) => r.kind !== "data").length}.</Text>
        <Switch label="Показать пропущенные строки и причины" checked={showSkipped} onChange={(e) => setShowSkipped(e.currentTarget.checked)} />
      </Group>
      <ScrollArea>
        <Table withTableBorder fz="xs" striped>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Брать</Table.Th><Table.Th>Стр.</Table.Th><Table.Th>Тип</Table.Th><Table.Th>Раздел</Table.Th><Table.Th>Блок</Table.Th>
              <Table.Th>Канал</Table.Th><Table.Th>Формат / площадка</Table.Th><Table.Th>Схема</Table.Th>
              <Table.Th className="num">Бюджет</Table.Th><Table.Th className="num">Медиаохват</Table.Th><Table.Th className="num">Просмотры</Table.Th>
              <Table.Th className="num">Норматив</Table.Th><Table.Th>В органику</Table.Th><Table.Th>Примечание</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {rows.map((r: any) => r.kind !== "data" ? (
              <Table.Tr key={r.row} style={{ opacity: 0.55 }}>
                <Table.Td /><Table.Td>{r.row}</Table.Td><Table.Td><Badge size="xs" color={KIND[r.kind].color} variant="light">{KIND[r.kind].label}</Badge></Table.Td>
                <Table.Td colSpan={11}>{r.label ? <b>{r.label} · </b> : null}{r.reason}</Table.Td>
              </Table.Tr>
            ) : (
              <Table.Tr key={r.row} style={{ opacity: r.include ? 1 : 0.45 }}>
                <Table.Td><Checkbox size="xs" checked={r.include} onChange={(e) => patch({ rows: { [String(r.row)]: { include: e.currentTarget.checked, section: r.section_override } } })} /></Table.Td>
                <Table.Td>{r.row}</Table.Td>
                <Table.Td />
                <Table.Td>
                  <Select size="xs" w={140} data={sections.map((s: any) => ({ value: s.code, label: s.name }))} value={r.section_override ?? r.section} allowDeselect={false}
                    onChange={(v) => patch({ rows: { [String(r.row)]: { include: r.include, section: v === r.section ? null : v } } })} />
                </Table.Td>
                <Table.Td>{blockTitle[r.block]}</Table.Td>
                <Table.Td>{r.channel}</Table.Td>
                <Table.Td>{r.platform ? `${r.platform}` : r.format}{r.content_type ? <Text span c="dimmed"> · {r.content_type}</Text> : null}</Table.Td>
                <Table.Td>{schemeName[r.scheme]}</Table.Td>
                <Table.Td className="num">{fmtInt(r.file.budget)}</Table.Td>
                <Table.Td className="num">{fmtInt(r.file.reach)}</Table.Td>
                <Table.Td className="num">{fmtInt(r.file.views)}</Table.Td>
                <Table.Td className="num">{r.values.org_pct != null ? `${fmtNum(r.values.org_pct)}%` : r.values.org_per_unit != null ? `${fmtInt(r.values.org_per_unit)} на ед.` : ""}</Table.Td>
                <Table.Td>{r.section === "PAID" ? (r.to_organic === false ? "нет" : "да") : ""}</Table.Td>
                <Table.Td><Text size="xs" c="orange">{r.note ?? ""}</Text></Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </ScrollArea>
      {p.row_diffs.length > 0 && (
        <Paper withBorder p="sm">
          <Title order={6} mb={4}>Где расчёт программы отличается от файла ({p.row_diffs.length})</Title>
          <Text size="xs" c="dimmed" mb={6}>На шаге «Сохранение» можно зафиксировать значения файла (они станут ручными правками — жёлтыми ячейками).</Text>
          <Table fz="xs" withTableBorder>
            <Table.Thead><Table.Tr><Table.Th>Стр.</Table.Th><Table.Th>Показатель</Table.Th><Table.Th className="num">В файле</Table.Th><Table.Th className="num">Расчёт программы</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {p.row_diffs.map((d: any, i: number) => (
                <Table.Tr key={i}><Table.Td>{d.row}</Table.Td><Table.Td>{d.field_name}</Table.Td><Table.Td className="num">{fmtNum(d.file)}</Table.Td><Table.Td className="num">{fmtNum(d.program)}</Table.Td></Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Paper>
      )}
    </Stack>
  );
}

function PreviewTotals({ preview }: { preview: any }) {
  if (!preview.totals.length) return <Alert color="gray">В файле не найдена итоговая строка для сверки.</Alert>;
  return (
    <Paper withBorder p="sm">
      <Group justify="space-between" mb={4}>
        <Title order={6}>Сверка с итогом файла (расчёт по набору «{preview.coef_set}», без фиксации значений)</Title>
        <Text size="sm">Бюджет маркетинг: <b>{fmtMoney(preview.budget.marketing)}</b></Text>
      </Group>
      <Table fz="sm" withTableBorder>
        <Table.Thead><Table.Tr><Table.Th>Показатель</Table.Th><Table.Th className="num">«ОБЩИЙ ИТОГ» в файле</Table.Th><Table.Th className="num">Сумма строк файла</Table.Th><Table.Th className="num">Программа</Table.Th><Table.Th /></Table.Tr></Table.Thead>
        <Table.Tbody>
          {preview.totals.map((t: any) => (
            <Table.Tr key={t.field}><Table.Td>{t.field_name}</Table.Td><Table.Td className="num">{fmtInt(t.file)}</Table.Td>
              <Table.Td className="num" c={t.file_rows != null && Math.abs(t.file_rows - t.file) > 0.5 ? "orange" : undefined}>{fmtInt(t.file_rows)}</Table.Td>
              <Table.Td className="num">{fmtInt(t.program)}</Table.Td>
              <Table.Td>{t.match ? <IconCheck size={16} color="green" /> : <IconX size={16} color="orange" />}</Table.Td></Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {preview.totals.some((t: any) => t.file_rows != null && Math.abs(t.file_rows - t.file) > 0.5) && (
        <Text size="xs" c="orange" mt={4}>Итог в файле не равен сумме его строк (оранжевым) — итоговая формула файла учитывает не все строки. Программа считает итог как сумму всех строк.</Text>
      )}
    </Paper>
  );
}

// --- Шаг 3 ----------------------------------------------------------------------

function SaveStep({ an, jobId, onDone }: { an: any; jobId: number; onDone: () => void }) {
  const { data: projects = [] } = useQuery<any[]>({ queryKey: ["projects"], queryFn: () => api.get("/api/projects") });
  const [target, setTarget] = useState("new");
  const [projectId, setProjectId] = useState<string | null>(null);
  const [label, setLabel] = useState("Импорт");
  const [fix, setFix] = useState(true);
  const [tpl, setTpl] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try {
      await api.post(`/api/imports/${jobId}/commit`, {
        project_id: target === "existing" && projectId ? Number(projectId) : null,
        version_label: label || "Импорт", fix_file_values: fix, save_template_name: tpl || null,
      });
      onDone();
    } finally {
      setBusy(false);
    }
  };
  return (
    <Stack mt="md" maw={720}>
      <Radio.Group label="Куда сохранить" value={target} onChange={setTarget}>
        <Stack gap={6} mt={6}>
          <Radio value="new" label={`Новый проект «${an.header.name ?? "без названия"}»`} />
          <Radio value="existing" label="Новой версией в существующий проект" />
        </Stack>
      </Radio.Group>
      {target === "existing" && <Select label="Проект" searchable data={projects.map((p) => ({ value: String(p.id), label: p.name }))} value={projectId} onChange={setProjectId} />}
      <TextInput label="Название версии" description="Например: Валид, 100 млн, Факт 2026" value={label} onChange={(e) => setLabel(e.currentTarget.value)} />
      <Switch checked={fix} onChange={(e) => setFix(e.currentTarget.checked)}
        label={`Сохранить цифры файла там, где расчёт отличается (${an.preview.row_diffs.length} знач.)`}
        description="Рекомендуется: МП будет точно как в файле, отличающиеся значения станут ручными правками (жёлтыми). Иначе — всё по текущим коэффициентам программы." />
      <TextInput label="Сохранить сопоставление колонок как шаблон" placeholder="Название шаблона (необязательно)" value={tpl} onChange={(e) => setTpl(e.currentTarget.value)} />
      <Text size="sm" c="dimmed">МП сохранится как черновик. Утвердить его можно после проверки.</Text>
      <Button w="fit-content" loading={busy} disabled={target === "existing" && !projectId} onClick={save}>Импортировать</Button>
    </Stack>
  );
}

// --- Отчёт ----------------------------------------------------------------------

export function ImportReport({ report, filename }: { report: any; filename: string }) {
  return (
    <Stack>
      <Breadcrumbs><Anchor component={Link} to="/import">Импорт</Anchor><Text>{filename}</Text></Breadcrumbs>
      <Group justify="space-between">
        <Title order={2}>Отчёт об импорте</Title>
        <Button component={Link} to={`/versions/${report.version_id}`}>Открыть МП</Button>
      </Group>
      <Text>Файл «{report.file}», лист «{report.sheet}» → проект «{report.project}», версия «{report.version_label}» (черновик).</Text>
      <SimpleGrid cols={{ base: 2, md: 4 }}>
        <Paper withBorder p="sm"><Text c="dimmed" size="sm">Загружено строк</Text><Text fw={700} size="xl">{report.loaded.length}</Text></Paper>
        <Paper withBorder p="sm"><Text c="dimmed" size="sm">Пропущено строк</Text><Text fw={700} size="xl">{report.skipped.length}</Text></Paper>
        <Paper withBorder p="sm"><Text c="dimmed" size="sm">Значений файла {report.fix_file_values ? "зафиксировано" : "отличается"}</Text><Text fw={700} size="xl">{report.fixed_values.length}</Text></Paper>
        <Paper withBorder p="sm"><Text c="dimmed" size="sm">Добавлено в справочники</Text><Text fw={700} size="xl">{report.created_dicts.length}</Text></Paper>
      </SimpleGrid>
      {report.totals.length > 0 && (
        <Paper withBorder p="sm">
          <Title order={5} mb={4}>Сверка итогов после сохранения</Title>
          <Table fz="sm"><Table.Thead><Table.Tr><Table.Th>Показатель</Table.Th><Table.Th className="num">«ОБЩИЙ ИТОГ» файла</Table.Th><Table.Th className="num">Сумма строк файла</Table.Th><Table.Th className="num">МП в программе</Table.Th><Table.Th /></Table.Tr></Table.Thead>
            <Table.Tbody>{report.totals.map((t: any) => (
              <Table.Tr key={t.field}><Table.Td>{t.field_name}</Table.Td><Table.Td className="num">{fmtInt(t.file)}</Table.Td><Table.Td className="num">{fmtInt(t.file_rows)}</Table.Td><Table.Td className="num">{fmtInt(t.program)}</Table.Td>
                <Table.Td>{t.match ? <Badge color="green" variant="light">совпадает</Badge>
                  : t.file_rows != null && Math.abs(t.file_rows - t.program) <= 0.5 ? <Badge color="orange" variant="light">итог файла ≠ сумме строк</Badge>
                  : <Badge color="red" variant="light">отличается</Badge>}</Table.Td></Table.Tr>))}
            </Table.Tbody></Table>
        </Paper>
      )}
      <Paper withBorder p="sm">
        <Title order={5} mb={4}>Загружено</Title>
        <Table fz="xs"><Table.Thead><Table.Tr><Table.Th>Стр. файла</Table.Th><Table.Th>Раздел</Table.Th><Table.Th>Строка</Table.Th><Table.Th>Схема</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>{report.loaded.map((r: any) => <Table.Tr key={r.row}><Table.Td>{r.row}</Table.Td><Table.Td>{r.section}</Table.Td><Table.Td>{r.text}</Table.Td><Table.Td>{r.scheme}</Table.Td></Table.Tr>)}</Table.Tbody></Table>
      </Paper>
      {report.fixed_values.length > 0 && (
        <Paper withBorder p="sm">
          <Title order={5} mb={4}>{report.fix_file_values ? "Зафиксированы значения файла (ручные правки)" : "Расчёт отличается от файла"}</Title>
          <Table fz="xs"><Table.Thead><Table.Tr><Table.Th>Стр.</Table.Th><Table.Th>Показатель</Table.Th><Table.Th className="num">Файл</Table.Th><Table.Th className="num">Расчёт программы</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>{report.fixed_values.map((d: any, i: number) => <Table.Tr key={i}><Table.Td>{d.row}</Table.Td><Table.Td>{d.field_name}</Table.Td><Table.Td className="num">{fmtNum(d.file)}</Table.Td><Table.Td className="num">{fmtNum(d.program)}</Table.Td></Table.Tr>)}</Table.Tbody></Table>
        </Paper>
      )}
      <Paper withBorder p="sm">
        <Title order={5} mb={4}>Пропущено и почему</Title>
        <Table fz="xs"><Table.Thead><Table.Tr><Table.Th>Стр.</Table.Th><Table.Th>Текст</Table.Th><Table.Th>Причина</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>{report.skipped.map((r: any, i: number) => <Table.Tr key={i}><Table.Td>{r.row}</Table.Td><Table.Td>{r.label}</Table.Td><Table.Td>{r.reason}</Table.Td></Table.Tr>)}</Table.Tbody></Table>
      </Paper>
      {report.created_dicts.length > 0 && <Alert color="blue" title="Добавлено в справочники">{report.created_dicts.join("; ")}</Alert>}
      {report.template_saved && <Alert color="green">Сохранён шаблон сопоставления «{report.template_saved}».</Alert>}
    </Stack>
  );
}
