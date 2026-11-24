import { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { isLocalDev } from '@/shared/config';
import { clearLoginRedirectGuard, hasLoginRedirectGuard, redirectToLogin } from '@/shared/lib/auth';
import { authApi, type CurrentUserInfo } from '../api/auth';
import { authKeys } from '../api/authKeys';
import { setupAuthInterceptors } from './setupAuthInterceptors';

setupAuthInterceptors();

interface UseAuthBootstrapReturn {
  isReady: boolean;
  needsDevLogin: boolean;
  accessDenied: boolean;
  username: string;
  markDevLoginDone: (me?: CurrentUserInfo) => void;
  retryLogin: () => void;
}

const responseStatus = (error: unknown): number | undefined => {
  if (typeof error !== 'object' || error === null || !('response' in error)) {
    return undefined;
  }
  return (error as { response?: { status?: number } }).response?.status;
};

/** Готовность auth: везде BFF cookie-сессия; в DEV без сессии — DevAuthGate. */
export const useAuthBootstrap = (): UseAuthBootstrapReturn => {
  const queryClient = useQueryClient();
  const [devLoginRequired, setDevLoginRequired] = useState(false);
  const [prodRedirectStarted, setProdRedirectStarted] = useState(false);
  const [accessDenied, setAccessDenied] = useState(false);

  const userQuery = useQuery({
    queryKey: authKeys.me(),
    queryFn: () => authApi.getMe(),
    enabled: !devLoginRequired && !prodRedirectStarted && !accessDenied,
    staleTime: 5 * 60 * 1000,
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });

  useEffect(() => {
    if (userQuery.isSuccess) {
      clearLoginRedirectGuard();
      setAccessDenied(false);
      return;
    }
    if (!userQuery.isError) {
      return;
    }

    const status = responseStatus(userQuery.error);

    if (isLocalDev && status === 401) {
      setDevLoginRequired(true);
      return;
    }

    if (status === 401 || status === 403) {
      if (hasLoginRedirectGuard()) {
        setAccessDenied(true);
        setProdRedirectStarted(false);
        return;
      }
      setProdRedirectStarted(true);
      redirectToLogin();
      return;
    }

    // IdP/сеть/503.
    setAccessDenied(true);
    setProdRedirectStarted(false);
  }, [userQuery.isSuccess, userQuery.isError, userQuery.error]);

  const markDevLoginDone = (me?: CurrentUserInfo) => {
    // /me уже успешен внутри DevAuthGate — кладём в кэш, без второго полноэкранного лоадера.
    if (me) {
      queryClient.setQueryData(authKeys.me(), me);
    }
    setDevLoginRequired(false);
  };

  const retryLogin = () => {
    clearLoginRedirectGuard();
    setAccessDenied(false);
    setProdRedirectStarted(true);
    redirectToLogin();
  };

  const waitingProdRedirect =
    prodRedirectStarted ||
    (!isLocalDev && !accessDenied && userQuery.isError && responseStatus(userQuery.error) === 401);

  // isLoading (v5) = первый запрос без данных. isFetching на фоне не трогаем UI:
  // иначе refetch /me размонтирует приложение и снова крутит LoadingPage ~2с.
  const isReady =
    !waitingProdRedirect && !accessDenied && (devLoginRequired || !userQuery.isLoading);

  return {
    isReady,
    needsDevLogin: devLoginRequired,
    accessDenied,
    username: userQuery.data?.full_name ?? '',
    markDevLoginDone,
    retryLogin,
  };
};
