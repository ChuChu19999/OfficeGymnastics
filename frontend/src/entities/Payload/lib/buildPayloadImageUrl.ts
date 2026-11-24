import { resolveApiUrl } from '@/shared/config';

/** Собрать URL вложения уведомления для <img>/<iframe> (auth — BFF cookie). */
export const buildPayloadImageUrl = (payloadId: string, cacheKey?: string | null): string => {
  const url = new URL(resolveApiUrl(`/api/v1/payloads/${payloadId}/image`));
  if (cacheKey) {
    url.searchParams.set('v', cacheKey);
  }
  return url.toString();
};
