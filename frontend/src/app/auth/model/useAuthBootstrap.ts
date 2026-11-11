import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { isLocalDev } from '@/shared/config';
import { clearLoginRedirectGuard, redirectToLogin } from '@/shared/lib/auth';
import { authApi } from '../api/auth';
import { authKeys } from '../api/authKeys';
import { setupAuthInterceptors } from './setupAuthInterceptors';

setupAuthInterceptors();

interface UseAuthBootstrapReturn {
  isReady: boolean;
  needsDevLogin: boolean;
  username: string;
  markDevLoginDone: () => void;
}

const isUnauthorized = (error: unknown): boolean => {
  if (typeof error !== 'object' || error === null || !('response' in error)) {
    return false;
  }
  const response = (error as { response?: { status?: number } }).response;
  return response?.status === 401;
};

/** Готовность auth: везде BFF cookie-сессия; в DEV без сессии — DevAuthGate. */
export const useAuthBootstrap = (): UseAuthBootstrapReturn => {
  const [devLoginRequired, setDevLoginRequired] = useState(false);
  const [prodRedirectStarted, setProdRedirectStarted] = useState(false);

  const userQuery = useQuery({
    queryKey: authKeys.me(),
    queryFn: () => authApi.getMe(),
    enabled: !devLoginRequired && !prodRedirectStarted,
    staleTime: 60 * 1000,
    retry: false,
    refetchOnWindowFocus: false,
  });

  useEffect(() => {
    if (userQuery.isSuccess) {
      clearLoginRedirectGuard();
      return;
    }
    if (!userQuery.isError || !isUnauthorized(userQuery.error)) {
      return;
    }
    if (isLocalDev) {
      setDevLoginRequired(true);
      return;
    }
    setProdRedirectStarted(true);
    redirectToLogin();
  }, [userQuery.isSuccess, userQuery.isError, userQuery.error]);

  const markDevLoginDone = () => {
    setDevLoginRequired(false);
    void userQuery.refetch();
  };

  const waitingProdRedirect =
    prodRedirectStarted || (!isLocalDev && userQuery.isError && isUnauthorized(userQuery.error));

  const isReady =
    !waitingProdRedirect && (devLoginRequired || (!userQuery.isLoading && !userQuery.isFetching));

  return {
    isReady,
    needsDevLogin: devLoginRequired,
    username: userQuery.data?.full_name ?? '',
    markDevLoginDone,
  };
};
