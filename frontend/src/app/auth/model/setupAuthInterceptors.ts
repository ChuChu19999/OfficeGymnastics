import { isLocalDev, axiosInstance } from '@/shared/config';
import { redirectToLogin } from '@/shared/lib/auth';

let installed = false;

const isAxiosUnauthorized = (error: unknown): boolean => {
  if (typeof error !== 'object' || error === null || !('response' in error)) {
    return false;
  }
  const response = (error as { response?: { status?: number } }).response;
  return response?.status === 401;
};

const requestUrl = (error: unknown): string => {
  if (typeof error !== 'object' || error === null || !('config' in error)) {
    return '';
  }
  return (error as { config?: { url?: string } }).config?.url ?? '';
};

/** Interceptor: 401 на API (кроме bootstrap /me и dev-login) → OIDC login. */
export const setupAuthInterceptors = (): void => {
  if (installed) {
    return;
  }
  installed = true;

  axiosInstance.interceptors.response.use(
    response => response,
    (error: unknown) => {
      if (!isAxiosUnauthorized(error)) {
        return Promise.reject(error instanceof Error ? error : new Error(String(error)));
      }

      const url = requestUrl(error);
      // /me обрабатывает useAuthBootstrap; dev-login — DevAuthGate.
      if (isLocalDev || url.includes('/api/v1/me') || url.includes('/api/v1/auth/dev-login')) {
        return Promise.reject(error instanceof Error ? error : new Error('Unauthorized'));
      }

      redirectToLogin();
      return Promise.reject(error instanceof Error ? error : new Error('Unauthorized'));
    }
  );
};
