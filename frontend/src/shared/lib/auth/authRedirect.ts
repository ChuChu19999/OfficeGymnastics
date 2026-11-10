/** Собрать return_to для Auth Service (относительный путь SPA). */
export const buildReturnTo = (): string => {
  const { pathname, search, hash } = window.location;
  return `${pathname}${search}${hash}` || '/';
};

/** Редирект на /auth/login Auth Service (PROD: app.gdu.ru). */
export const redirectToLogin = (): void => {
  const returnTo = encodeURIComponent(buildReturnTo());
  window.location.href = `/auth/login?return_to=${returnTo}`;
};
