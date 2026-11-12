/** Варианты логина из ответа HR: короткий и полный (если в ad_login уже есть @). Без суффикса из env. */
export const buildLoginOptions = (adLogin: string | null | undefined): string[] => {
  const raw = (adLogin ?? '').trim();
  if (!raw) {
    return [];
  }
  const atIndex = raw.indexOf('@');
  if (atIndex <= 0) {
    return [raw];
  }
  const shortLogin = raw.slice(0, atIndex);
  if (!shortLogin) {
    return [raw];
  }
  if (shortLogin === raw) {
    return [raw];
  }
  return [shortLogin, raw];
};
