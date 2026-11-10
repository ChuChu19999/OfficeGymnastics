import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { isLocalDev } from '@/shared/config';
import { tokenStorage } from '@/shared/lib/auth';
import { authApi } from '../api/auth';
import { authKeys } from '../api/authKeys';

interface UseAuthBootstrapReturn {
  isReady: boolean;
  needsDevLogin: boolean;
  username: string;
  markDevTokenReady: () => void;
}

/** Готовность auth: PROD (app.gdu.ru) — cookie-сессия; DEV — самописный токен. */
export const useAuthBootstrap = (): UseAuthBootstrapReturn => {
  const [devTokenPresent, setDevTokenPresent] = useState(() =>
    isLocalDev ? Boolean(tokenStorage.get()) : true
  );

  const needsDevLogin = isLocalDev && !devTokenPresent;
  const canFetchUser = !needsDevLogin;

  const userQuery = useQuery({
    queryKey: authKeys.me(),
    queryFn: () => authApi.getMe(),
    enabled: canFetchUser,
    staleTime: 60 * 1000,
    retry: false,
  });

  const markDevTokenReady = () => {
    setDevTokenPresent(Boolean(tokenStorage.get()));
  };

  const isReady = needsDevLogin || (!userQuery.isLoading && !userQuery.isFetching);

  return {
    isReady,
    needsDevLogin,
    username: userQuery.data?.full_name ?? '',
    markDevTokenReady,
  };
};
