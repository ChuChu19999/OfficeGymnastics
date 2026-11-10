export const API_URL = import.meta.env.VITE_API_URL;

/** Локальная разработка с самописным Bearer (без session cookie). */
export const isLocalDev = import.meta.env.VITE_DEV === '3';
