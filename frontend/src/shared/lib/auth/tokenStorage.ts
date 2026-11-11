const LOGIN_BLOCKED_KEY = 'office_gymnastics_dev_login_blocked';

/** Флаг: автовыпуск DEV-сессии после 401 не повторять (анти-цикл reload). */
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
