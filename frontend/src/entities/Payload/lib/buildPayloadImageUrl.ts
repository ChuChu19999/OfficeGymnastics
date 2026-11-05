import { API_URL } from '@/shared/config';
import { KeycloakService } from '@/shared/lib/keycloak';

/** Собрать URL изображения уведомления для <img> (с access_token при наличии). */
export const buildPayloadImageUrl = (payloadId: string, cacheKey?: string | null): string => {
  const url = new URL(`${API_URL}/api/v1/payloads/${payloadId}/image`);
  const token = KeycloakService.getToken();
  if (token) {
    url.searchParams.set('access_token', token);
  }
  if (cacheKey) {
    url.searchParams.set('v', cacheKey);
  }
  return url.toString();
};
