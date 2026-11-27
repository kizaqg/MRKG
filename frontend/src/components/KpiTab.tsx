// Карточка ПК: КПЭ по кварталам. Расчётные — из МП, ручные (и МИ) можно вводить по кварталам или одним числом за год.
import { useQuery } from "@tanstack/react-query";
import { NumberInput, ScrollArea, Table, Text, Title, Stack } from "@mantine/core";
import { api } from "../api";
import { fmtDec, fmtInt, fmtPct } from "../format";
import { useKpiDefs } from "../hooks";

const EDITABLE_COMPUTED = new Set(["media_index"]);

export default function KpiTab({ version, calc, readOnly, onChanged }: { version: any; calc: any; readOnly: boolean; onChanged: () => void }) {
  const { data: defs = [] } = useKpiDefs();
  const { data: benchmarks = [] } = useQuery<any[]>({ queryKey: ["benchmarks"], queryFn: () => api.get("/api/benchmarks") });
  const manual = (code: string, q: number) => version.kpi_manual.find((k: any) => k.kpi_code === code && k.quarter === q)?.value;
  const isPct = (code: string) => code.startsWith("depth");
  const fmt = (code: string, v: any) => (v == null ? "" : isPct(code) ? fmtPct(v) : code === "media_index" ? fmtDec(v) : fmtInt(v));
  const save = async (code: string, q: number, value: number | null) => {
    await api.put(`/api/versions/${version.id}/kpi`, [{ kpi_code: code, quarter: q, value }]);
    onChanged();
  };
  const cell = (code: string, q: number, shown: any, editable: boolean) => {
    if (!editable || readOnly) return <Text size="sm" className="num">{fmt(code, shown)}</Text>;
    const m = manual(code, q);
    return (
      <NumberInput key={`${code}-${q}-${m}`} size="xs" hideControls thousandSeparator=" " decimalSeparator="," suffix={isPct(code) ? "%" : undefined}
        placeholder={shown != null ? fmt(code, shown) : ""}
        defaultValue={m == null ? "" : isPct(code) ? m * 100 : m}
        styles={{ input: { textAlign: "right", background: m != null ? "var(--mantine-color-yellow-light)" : undefined } }}
        onBlur={(e) => {
          const raw = e.currentTarget.value.replace(/\s/g, "").replace(",", ".").replace("%", "");
          const v = raw === "" ? null : Number(raw) / (isPct(code) ? 100 : 1);
          if (v !== (m ?? null)) save(code, q, v);
        }} />
    );
  };
  const uc = calc.unit_costs;
  return (
    <Stack>
      <ScrollArea>
        <Table withTableBorder withColumnBorders fz="sm">
          <Table.Thead>
            <Table.Tr><Table.Th>Проектный КПЭ</Table.Th><Table.Th ta="center">План года</Table.Th>
              {calc.quarters.map((q: string) => <Table.Th key={q} ta="center">{q}</Table.Th>)}</Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {defs.map((d) => {
              const k = calc.kpi[d.code] ?? { year: null, quarters: [null, null, null, null] };
              const editable = !d.is_computed || EDITABLE_COMPUTED.has(d.code);
              return (
                <Table.Tr key={d.code}>
                  <Table.Td>{d.name}{d.is_computed ? "" : <Text span c="dimmed" size="xs"> · вручную</Text>}</Table.Td>
                  <Table.Td w={150}>{cell(d.code, 0, k.year, editable)}</Table.Td>
                  {[0, 1, 2, 3].map((i) => <Table.Td key={i} w={150}>{cell(d.code, i + 1, k.quarters[i], editable)}</Table.Td>)}
                </Table.Tr>
              );
            })}
          </Table.Tbody>
        </Table>
      </ScrollArea>
      <Text size="xs" c="dimmed">Жёлтые поля — введены вручную. «План года» одним числом заменяет сумму кварталов. МИ считается из PR, но его можно ввести вручную.</Text>
      <Title order={5}>Стоимость контакта и бенчмарки</Title>
      <Table withTableBorder fz="sm" maw={900}>
        <Table.Thead><Table.Tr><Table.Th>Проект</Table.Th><Table.Th>Год / вид</Table.Th><Table.Th className="num">₽ за 1 МО</Table.Th>
          <Table.Th className="num">₽ за субсидийного</Table.Th><Table.Th className="num">₽ за активного</Table.Th><Table.Th className="num">Глубина</Table.Th></Table.Tr></Table.Thead>
        <Table.Tbody>
          <Table.Tr fw={700}><Table.Td>Этот МП</Table.Td><Table.Td>{version.label}</Table.Td>
            <Table.Td className="num">{fmtDec(uc.per_reach)}</Table.Td><Table.Td className="num">{fmtDec(uc.per_subsidized)}</Table.Td>
            <Table.Td className="num">{fmtDec(uc.per_active)}</Table.Td><Table.Td className="num">{fmtPct(uc.depth)}</Table.Td></Table.Tr>
          {benchmarks.map((b) => (
            <Table.Tr key={b.id}><Table.Td>{b.project_name}</Table.Td><Table.Td>{b.year} {b.kind}</Table.Td>
              <Table.Td className="num">{fmtDec(b.per_reach)}</Table.Td><Table.Td className="num">{fmtDec(b.per_subsidized)}</Table.Td>
              <Table.Td className="num">{fmtDec(b.per_active)}</Table.Td><Table.Td className="num">{fmtPct(b.depth)}</Table.Td></Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Stack>
  );
}
