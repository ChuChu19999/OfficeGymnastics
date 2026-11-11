import { API_URL } from '@/shared/config';

/** Собрать URL изображения уведомления для <img> (auth — BFF cookie). */
export const buildPayloadImageUrl = (payloadId: string, cacheKey?: string | null): string => {
  const url = new URL(`${API_URL}/api/v1/payloads/${payloadId}/image`);
  if (cacheKey) {
    url.searchParams.set('v', cacheKey);
  }
  return url.toString();
};
