/** База API. В DEV пустая строка = same-origin + Vite proxy /api. */
export const API_URL = import.meta.env.VITE_API_URL ?? '';

/**
 * Только Vite dev-server (import.meta.env.DEV).
 * VITE_DEV в .env нельзя использовать: файл попадает в Docker и зашивает DEV в прод.
 */
export const isLocalDev = import.meta.env.DEV === true;
