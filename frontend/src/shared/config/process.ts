/** База API. В DEV пустая строка = same-origin + Vite proxy /api. */
export const API_URL = import.meta.env.VITE_API_URL ?? '';

/**
 * Только Vite dev-server (import.meta.env.DEV).
 * VITE_DEV в .env нельзя использовать: файл попадает в Docker и зашивает DEV в прод.
 */
export const isLocalDev = import.meta.env.DEV === true;

/**
 * Собрать абсолютный URL API-пути.
 * При пустом API_URL — same-origin (Vite proxy), иначе new URL(path) без base падает.
 */
export const resolveApiUrl = (path: string): string => {
  const base =
    API_URL || (typeof window !== 'undefined' ? window.location.origin : 'http://127.0.0.1');
  return new URL(path, base.endsWith('/') ? base : `${base}/`).toString();
};
