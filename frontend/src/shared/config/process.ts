/** База API. В DEV пустая строка = same-origin + Vite proxy /api. */
export const API_URL = import.meta.env.VITE_API_URL ?? '';

/**
 * Только Vite dev-server (import.meta.env.DEV).
 * VITE_DEV в .env нельзя использовать: файл попадает в Docker и зашивает DEV в прод.
 */
export const isLocalDev = import.meta.env.DEV === true;

/**
 * Собрать полный URL API-пути склейкой base + path, как axios.
 * Absolute path через new URL сбрасывает префикс приложения.
 */
export const resolveApiUrl = (path: string): string => {
  const suffix = path.startsWith('/') ? path : `/${path}`;
  if (API_URL) {
    return `${API_URL.replace(/\/+$/, '')}${suffix}`;
  }
  const viteBase = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '');
  if (typeof window !== 'undefined') {
    return `${window.location.origin}${viteBase}${suffix}`;
  }
  return `${viteBase}${suffix}`;
};
