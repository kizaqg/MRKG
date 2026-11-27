import { Badge } from "@mantine/core";

const COLORS: Record<string, string> = { draft: "blue", approved: "green", archived: "gray" };
const NAMES: Record<string, string> = { draft: "Черновик", approved: "Утверждён", archived: "Архив" };

export default function StatusBadge({ status }: { status: string }) {
  return <Badge color={COLORS[status]} variant="light">{NAMES[status] ?? status}</Badge>;
}
