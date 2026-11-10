import { useEffect } from 'react';
import { isLocalDev, axiosInstance } from '@/shared/config';
import { devLoginBlock, redirectToLogin, tokenStorage } from '@/shared/lib/auth';

let isAuthRedirectStarted = false;

const isAxiosUnauthorized = (error: unknown): boolean => {
  if (typeof error !== 'object' || error === null || !('response' in error)) {
    return false;
  }
  const response = (error as { response?: { status?: number } }).response;
  return response?.status === 401;
};

const isGenerateTokenRequest = (error: unknown): boolean => {
  if (typeof error !== 'object' || error === null || !('config' in error)) {
    return false;
  }
  const url = (error as { config?: { url?: string } }).config?.url ?? '';
  return url.includes('/api/v1/auth/generate-token/');
};

export const useAxiosInterceptors = () => {
  useEffect(() => {
    const requestInterceptor = axiosInstance.interceptors.request.use(
      config => {
        if (isLocalDev) {
          const token = tokenStorage.get();
          if (token) {
            config.headers.Authorization = `Bearer ${token}`;
          }
        }
        return config;
      },
      (error: unknown) => {
        return Promise.reject(
          error instanceof Error ? error : new Error('Request interceptor error')
        );
      }
    );

    const responseInterceptor = axiosInstance.interceptors.response.use(
      response => response,
      (error: unknown) => {
        if (!isAxiosUnauthorized(error)) {
          return Promise.reject(error instanceof Error ? error : new Error(String(error)));
        }

        // Ошибка выпуска токена обрабатывается на DevAuthGate, без reload-цикла.
        if (isGenerateTokenRequest(error)) {
          return Promise.reject(error instanceof Error ? error : new Error('Unauthorized'));
        }

        if (isLocalDev) {
          tokenStorage.clear();
          if (!isAuthRedirectStarted) {
            isAuthRedirectStarted = true;
            devLoginBlock.block();
            window.location.assign('/');
          }
          return Promise.reject(error instanceof Error ? error : new Error('Unauthorized'));
        }

        if (!isAuthRedirectStarted) {
          isAuthRedirectStarted = true;
          redirectToLogin();
        }
        return Promise.reject(error instanceof Error ? error : new Error('Unauthorized'));
      }
    );

    return () => {
      axiosInstance.interceptors.request.eject(requestInterceptor);
      axiosInstance.interceptors.response.eject(responseInterceptor);
    };
  }, []);
};
