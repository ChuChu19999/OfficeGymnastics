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

/** Редирект на BFF OIDC login один раз (иначе Loading ↔ 401 зацикливаются). */
export const redirectToLogin = (): void => {
  try {
    if (sessionStorage.getItem(LOGIN_REDIRECT_GUARD_KEY) === '1') {
      return;
    }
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
