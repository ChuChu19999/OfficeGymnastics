import { API_URL, isLocalDev } from '@/shared/config';
import { tokenStorage } from '@/shared/lib/auth';

/** Собрать URL изображения уведомления для <img> (с access_token при наличии). */
export const buildPayloadImageUrl = (payloadId: string, cacheKey?: string | null): string => {
  const url = new URL(`${API_URL}/api/v1/payloads/${payloadId}/image`);
  if (isLocalDev) {
    const token = tokenStorage.get();
    if (token) {
      url.searchParams.set('access_token', token);
    }
  }
  if (cacheKey) {
    url.searchParams.set('v', cacheKey);
  }
  return url.toString();
};
