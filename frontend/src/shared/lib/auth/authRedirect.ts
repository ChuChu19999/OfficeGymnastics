import { API_URL } from '@/shared/config';

const LOGIN_REDIRECT_GUARD_KEY = 'og_bff_login_redirect';

/** Собрать return_to для BFF login (полный URL текущей страницы SPA). */
export const buildReturnTo = (): string => window.location.href;

/** Сбросить анти-цикл после успешного /me. */
export const clearLoginRedirectGuard = (): void => {
  try {
    sessionStorage.removeItem(LOGIN_REDIRECT_GUARD_KEY);
  } catch {
    // ignore
  }
};

/** Уже уходили на login в этой вкладке (вернулись без сессии / IdP недоступен). */
export const hasLoginRedirectGuard = (): boolean => {
  try {
    return sessionStorage.getItem(LOGIN_REDIRECT_GUARD_KEY) === '1';
  } catch {
    return false;
  }
};

/** Редирект на BFF OIDC login один раз (иначе Loading ↔ 401 зацикливаются). */
export const redirectToLogin = (): void => {
  if (hasLoginRedirectGuard()) {
    return;
  }
  try {
    sessionStorage.setItem(LOGIN_REDIRECT_GUARD_KEY, '1');
  } catch {
    // ignore
  }

  const path = window.location.pathname;
  if (path.includes('/api/v1/auth/login') || path.includes('/api/v1/auth/callback')) {
    return;
  }

  const returnTo = encodeURIComponent(buildReturnTo());
  window.location.replace(`${API_URL}/api/v1/auth/login?return_to=${returnTo}`);
};
