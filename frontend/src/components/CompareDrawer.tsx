// Сравнение МП по другому набору коэффициентов: «что будет, если считать по новой / старой методике».
import { useEffect, useState } from "react";
import { Drawer, Select, Stack, Table, Text } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { fmtDec, fmtInt } from "../format";
import { useCoefSets, useKpiDefs } from "../hooks";

const METRICS: [string, string][] = [["reach", "Медиаохват"], ["views", "Просмотры"], ["subsidized", "Субсидийные"], ["active", "Активные"], ["views50", "Просмотры 50%+"]];

export default function CompareDrawer({ version, opened, onClose }: { version: any; opened: boolean; onClose: () => void }) {
  const { data: sets = [], refetch: refetchSets } = useCoefSets();
  useEffect(() => { if (opened) refetchSets(); }, [opened, refetchSets]);
  const { data: kpiDefs = [] } = useKpiDefs();
  const current = version.calc.coef_set?.id;
  const [setId, setSetId] = useState<string | null>(null);
  const { data } = useQuery<any>({
    queryKey: ["compare", version.id, setId, version.updated_at],
    queryFn: () => api.get(`/api/versions/${version.id}/compare?coef_set_id=${setId}`),
    enabled: !!setId && opened,
  });
  const delta = (d: any) => (d ? <Text span size="sm" c={d.delta > 0 ? "green" : d.delta < 0 ? "red" : undefined}>{d.delta > 0 ? "+" : ""}{fmtInt(d.delta)}{d.pct != null ? ` (${d.pct > 0 ? "+" : ""}${fmtDec(d.pct)}%)` : ""}</Text> : null);
  return (
    <Drawer opened={opened} onClose={onClose} position="right" size="xl" title="Сравнить с другим набором коэффициентов">
      <Stack>
        <Text size="sm">Сейчас МП считается по набору «{version.calc.coef_set?.title ?? "—"}». Сам МП не меняется — это только сравнение.</Text>
        <Select label="Набор для сравнения" placeholder="Выберите набор" value={setId} onChange={setSetId}
          data={sets.filter((s) => s.id !== current).map((s) => ({ value: String(s.id), label: `${s.title} (с ${s.valid_from.split("-").reverse().join(".")})` }))} />
        {data && (
          <>
            <Table withTableBorder fz="sm">
              <Table.Thead><Table.Tr><Table.Th>Общий итог</Table.Th><Table.Th className="num">Сейчас</Table.Th><Table.Th className="num">По набору</Table.Th><Table.Th className="num">Разница</Table.Th></Table.Tr></Table.Thead>
              <Table.Tbody>
                {METRICS.map(([k, l]) => { const d = data.totals.all[k]; return (
                  <Table.Tr key={k}><Table.Td>{l}</Table.Td><Table.Td className="num">{fmtInt(d?.base)}</Table.Td><Table.Td className="num">{fmtInt(d?.other)}</Table.Td><Table.Td className="num">{delta(d)}</Table.Td></Table.Tr>); })}
                {[["per_reach", "₽ за 1 МО"], ["per_subsidized", "₽ за субсидийного"], ["per_active", "₽ за активного"]].map(([k, l]) => { const d = data.unit_costs[k]; return (
                  <Table.Tr key={k}><Table.Td>{l}</Table.Td><Table.Td className="num">{fmtDec(d?.base)}</Table.Td><Table.Td className="num">{fmtDec(d?.other)}</Table.Td>
                    <Table.Td className="num">{d ? `${d.delta > 0 ? "+" : ""}${fmtDec(d.delta)}` : ""}</Table.Td></Table.Tr>); })}
              </Table.Tbody>
            </Table>
            <Table withTableBorder fz="sm">
              <Table.Thead><Table.Tr><Table.Th>КПЭ (год)</Table.Th><Table.Th className="num">Сейчас</Table.Th><Table.Th className="num">По набору</Table.Th></Table.Tr></Table.Thead>
              <Table.Tbody>
                {kpiDefs.filter((k) => k.is_computed).map((k) => (
                  <Table.Tr key={k.code}><Table.Td>{k.name}</Table.Td><Table.Td className="num">{fmtInt(data.kpi[k.code]?.base)}</Table.Td><Table.Td className="num">{fmtInt(data.kpi[k.code]?.other)}</Table.Td></Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </>
        )}
      </Stack>
    </Drawer>
  );
}
