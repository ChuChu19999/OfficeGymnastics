const STORAGE_KEY = 'office_gymnastics_dev_access_token';
const LOGIN_BLOCKED_KEY = 'office_gymnastics_dev_login_blocked';

/** Хранение самописного JWT только для локальной разработки (VITE_DEV=3). */
export const tokenStorage = {
  get: (): string | null => {
    try {
      return localStorage.getItem(STORAGE_KEY);
    } catch {
      return null;
    }
  },
  set: (token: string): void => {
    localStorage.setItem(STORAGE_KEY, token);
  },
  clear: (): void => {
    localStorage.removeItem(STORAGE_KEY);
  },
};

/** Флаг: автовыпуск после 401 не повторять (анти-цикл reload). */
export const devLoginBlock = {
  isBlocked: (): boolean => {
    try {
      return sessionStorage.getItem(LOGIN_BLOCKED_KEY) === '1';
    } catch {
      return false;
    }
  },
  block: (): void => {
    try {
      sessionStorage.setItem(LOGIN_BLOCKED_KEY, '1');
    } catch {
      // ignore
    }
  },
  clear: (): void => {
    try {
      sessionStorage.removeItem(LOGIN_BLOCKED_KEY);
    } catch {
      // ignore
    }
  },
};
