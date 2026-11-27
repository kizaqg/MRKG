// План по месяцам и касса. Менеджер задаёт долю бюджета Digital на каждый месяц (в % или ₽).
import { useEffect, useState } from "react";
import { Alert, Badge, Group, NumberInput, ScrollArea, Table, Text } from "@mantine/core";
import { api } from "../api";
import { fmtInt, fmtMoney } from "../format";

const ROWS: [string, string][] = [
  ["expense", "Расход (маркетинг), ₽"], ["expense_outdoor", "Расход (наружка), ₽"], ["reach", "Медиаохват"],
  ["views", "Просмотры"], ["subsidized", "Субсидийные"], ["active", "Активные"], ["views50", "Просмотры 50%+"], ["media_index", "МИ"],
];

export default function MonthsTab({ version, calc, readOnly, onChanged }: { version: any; calc: any; readOnly: boolean; onChanged: () => void }) {
  const [shares, setShares] = useState<number[]>(version.month_shares);
  useEffect(() => setShares(version.month_shares), [version.month_shares]);
  // База для «₽ в месяц»: бюджет разделов, которые делятся раскладкой (Платный + Органика)
  const splitBudget = (calc.sections.PAID?.total.budget ?? 0) + (calc.sections.ORGANIC?.total.budget ?? 0);
  const sum = shares.reduce((a, b) => a + (b || 0), 0);
  const saveShares = async (next: number[]) => {
    if (JSON.stringify(next) === JSON.stringify(version.month_shares)) return;
    await api.patch(`/api/versions/${version.id}`, { month_shares: next });
    onChanged();
  };
  const setAt = (i: number, v: number) => setShares((s) => s.map((x, j) => (j === i ? v : x)));
  const total = (k: string) => calc.months.reduce((a: number, m: any) => a + (m[k] || 0), 0);
  const tail = calc.cash.slice(12).filter((x: any) => x.value);

  return (
    <>
      <Group mb="sm">
        <Text size="sm">Сумма % по месяцам:</Text>
        <Badge color={Math.abs(sum - 100) < 1e-6 ? "green" : "red"} variant="light">{fmtInt(sum)}%</Badge>
        <Text size="sm" c="dimmed">Раскладка общая для разделов «Платный» и «Органика». ТВ, PR, блогеры, кастомные каналы — целиком в месяц исполнения, наружка — в месяц старта.</Text>
      </Group>
      <ScrollArea>
        <Table withTableBorder withColumnBorders className="months" fz="sm">
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Показатель</Table.Th>
              {calc.months.map((m: any) => <Table.Th key={m.index} ta="center">{m.label}<br /><Text span size="xs" c="dimmed">{m.quarter}</Text></Table.Th>)}
              <Table.Th ta="center">Итого</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            <Table.Tr>
              <Table.Td fw={600}>% месяца</Table.Td>
              {shares.map((v, i) => (
                <Table.Td key={i} p={2}>
                  <NumberInput size="xs" w={78} value={v} min={0} max={100} decimalSeparator="," disabled={readOnly} hideControls
                    onChange={(x) => setAt(i, Number(x) || 0)} onBlur={() => saveShares(shares)} />
                </Table.Td>
              ))}
              <Table.Td className="num" fw={600}>{fmtInt(sum)}%</Table.Td>
            </Table.Tr>
            <Table.Tr>
              <Table.Td fw={600}>Бюджет Digital, ₽</Table.Td>
              {shares.map((v, i) => (
                <Table.Td key={i} p={2}>
                  <NumberInput size="xs" w={110} value={Math.round((splitBudget * v) / 100)} min={0} thousandSeparator=" " hideControls
                    disabled={readOnly || !splitBudget}
                    onBlur={(e) => {
                      const amount = Number(e.currentTarget.value.replace(/\s/g, "")) || 0;
                      const next = shares.map((x, j) => (j === i ? Math.round((amount / splitBudget) * 100 * 10000) / 10000 : x));
                      setShares(next);
                      saveShares(next);
                    }} />
                </Table.Td>
              ))}
              <Table.Td className="num">{fmtInt(splitBudget)}</Table.Td>
            </Table.Tr>
            {ROWS.map(([k, label]) => (
              <Table.Tr key={k}>
                <Table.Td>{label}</Table.Td>
                {calc.months.map((m: any) => <Table.Td key={m.index} className="num">{m[k] ? fmtInt(m[k]) : ""}</Table.Td>)}
                <Table.Td className="num" fw={600}>{fmtInt(total(k))}</Table.Td>
              </Table.Tr>
            ))}
            <Table.Tr bg="var(--mantine-color-indigo-light)">
              <Table.Td fw={700}>Касса (+{version.cash_shift} мес.)</Table.Td>
              {calc.months.map((m: any) => <Table.Td key={m.index} className="num" fw={600}>{m.cash ? fmtInt(m.cash) : ""}</Table.Td>)}
              <Table.Td className="num" fw={700}>{fmtInt(calc.cash.reduce((a: number, x: any) => a + x.value, 0))}</Table.Td>
            </Table.Tr>
          </Table.Tbody>
        </Table>
      </ScrollArea>
      {tail.length > 0 && (
        <Alert mt="sm" color="gray" title="Касса за пределами 12-месячной сетки">
          {tail.map((x: any) => `${x.label} — ${fmtMoney(x.value)}`).join("; ")}
        </Alert>
      )}
    </>
  );
}
