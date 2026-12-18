import { getItem } from '../state/stateStore';

// Roll on demonstratsioon, mitte autoriseerimine: sama endpoint annab rolli järgi erineva vastuse (TK 5.1.5).
export const ROLE_KEY = 'role';
export const API_BASE = '/epr/v1';

export interface ApiResult<T> {
  status: number; // 0 = võrgutõrge
  ok: boolean;
  data: T | null;
}

export interface ApiOptions {
  body?: unknown;
  role?: string;
  query?: Record<string, string>;
}

export async function apiRequest<T>(
  method: string,
  path: string,
  options: ApiOptions = {},
): Promise<ApiResult<T>> {
  const role = options.role ?? getItem<string | null>(ROLE_KEY, null);
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (role) headers['x-role'] = role;
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';

  const search = options.query ? `?${new URLSearchParams(options.query).toString()}` : '';
  try {
    const response = await fetch(`${API_BASE}${path}${search}`, {
      method,
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
    const json = (await response.json().catch(() => null)) as { response?: T } | null;
    // Ruuter pakib vastuse väljale "response".
    return { status: response.status, ok: response.ok, data: json?.response ?? null };
  } catch {
    return { status: 0, ok: false, data: null };
  }
}
