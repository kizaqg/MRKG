// Поля, которые сохраняются при уходе с поля (onBlur) — без кнопки «Сохранить».
import { useEffect, useState } from "react";
import { NumberInput, Select, Textarea, TextInput } from "@mantine/core";

type Base = { label: string; value: any; onSave: (v: any) => void; disabled?: boolean; description?: string; w?: any };

export function TextField({ label, value, onSave, disabled, description, w, multiline }: Base & { multiline?: boolean }) {
  const [v, setV] = useState(value ?? "");
  useEffect(() => setV(value ?? ""), [value]);
  const save = () => { if ((value ?? "") !== v) onSave(v === "" ? null : v); };
  const C: any = multiline ? Textarea : TextInput;
  return <C label={label} description={description} value={v} disabled={disabled} w={w} autosize={multiline ? true : undefined}
    minRows={multiline ? 2 : undefined} maxRows={multiline ? 6 : undefined}
    onChange={(e: any) => setV(e.currentTarget.value)} onBlur={save} />;
}

export function DateField({ label, value, onSave, disabled, description, w, month }: Base & { month?: boolean }) {
  const toInput = (x: string | null) => (x ? (month ? x.slice(0, 7) : x) : "");
  const [v, setV] = useState(toInput(value));
  useEffect(() => setV(toInput(value)), [value]);
  const save = () => {
    if (v === toInput(value)) return;
    onSave(v ? (month ? `${v}-01` : v) : null);
  };
  return <TextInput label={label} description={description} type={month ? "month" : "date"} value={v} disabled={disabled} w={w}
    onChange={(e) => setV(e.currentTarget.value)} onBlur={save} />;
}

export function NumField({ label, value, onSave, disabled, description, w, suffix, min = 0, max }: Base & { suffix?: string; min?: number; max?: number }) {
  const [v, setV] = useState<any>(value ?? "");
  useEffect(() => setV(value ?? ""), [value]);
  const save = () => { const n = v === "" ? null : Number(v); if (n !== (value ?? null)) onSave(n); };
  return <NumberInput label={label} description={description} value={v} disabled={disabled} w={w} min={min} max={max}
    thousandSeparator=" " decimalSeparator="," suffix={suffix} onChange={setV} onBlur={save} />;
}

export function DictSelect({ label, value, onSave, disabled, items, w, placeholder, clearable = true }:
  Base & { items: { id: number; name: string; is_active?: boolean }[]; placeholder?: string; clearable?: boolean }) {
  return <Select label={label} w={w} disabled={disabled} placeholder={placeholder} clearable={clearable} searchable
    data={items.filter((i) => i.is_active !== false || i.id === value).map((i) => ({ value: String(i.id), label: i.name }))}
    value={value != null ? String(value) : null} onChange={(x) => onSave(x ? Number(x) : null)} />;
}
