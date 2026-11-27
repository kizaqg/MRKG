// Клиент API. Все расчёты делает backend; интерфейс только показывает и отправляет ввод.
import { notifications } from "@mantine/notifications";

async function request<T = any>(method: string, url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, {
    method,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let msg = `Ошибка ${res.status}`;
    try {
      const j = await res.json();
      if (typeof j.detail === "string") msg = j.detail;
      else if (Array.isArray(j.detail)) msg = j.detail.map((d: any) => d.msg).join("; ");
    } catch {
      /* ответ не JSON */
    }
    notifications.show({ color: "red", title: "Не сохранено", message: msg });
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  get: <T = any>(url: string) => request<T>("GET", url),
  post: <T = any>(url: string, body: unknown = {}) => request<T>("POST", url, body),
  patch: <T = any>(url: string, body: unknown) => request<T>("PATCH", url, body),
  put: <T = any>(url: string, body: unknown) => request<T>("PUT", url, body),
  del: <T = any>(url: string) => request<T>("DELETE", url),
};

export type DictItem = { id: number; kind: string; name: string; parent_id: number | null; sort: number; is_active: boolean };
export type Dicts = Record<string, DictItem[]>;
export type Meta = {
  sections: { code: string; name: string; default_scheme: string }[];
  schemes: { code: string; name: string; inputs: string[] }[];
  fields: Record<string, string>;
  metrics: Record<string, string>;
  bases: Record<string, string>;
  statuses: Record<string, string>;
  dict_kinds: Record<string, string>;
};
