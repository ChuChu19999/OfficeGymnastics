import { useRef } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp, ConfigProvider } from 'antd';
import ruRU from 'antd/locale/ru_RU';
import { AccessDeniedPage } from '@/pages/AccessDeniedPage';
import { HomePage } from '@/pages/HomePage';
import { LoadingPage } from '@/pages/LoadingPage';
import { NotifyProvider } from '@/shared/lib/notify';
import { AppErrorBoundary } from './AppErrorBoundary';
import { DevAuthGate, useAuthBootstrap, useAxiosInterceptors } from './auth';
import { AppLayout } from './layouts';
import { HelpPage, NotFoundPage, NotificationsPage, RegistrationsPage } from './lazyPages';

import '@/shared/assets';
import './App.css';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30 * 1000,
      gcTime: 5 * 60 * 1000,
      refetchOnWindowFocus: true,
      refetchOnReconnect: true,
      retry: 2,
      retryDelay: attemptIndex => Math.min(1000 * 2 ** attemptIndex, 10000),
    },
  },
});

const routerBasename = import.meta.env.BASE_URL.replace(/\/$/, '') || undefined;

function AppRoutes({ username }: { username: string }) {
  return (
    <BrowserRouter basename={routerBasename}>
      <Routes>
        <Route path="/" element={<AppLayout username={username} />}>
          <Route index element={<HomePage />} />
          <Route path="notifications" element={<NotificationsPage />} />
          <Route path="registrations" element={<RegistrationsPage />} />
          <Route path="help" element={<HelpPage />} />
          <Route path="broadcast" element={<Navigate to="/notifications" replace />} />
          <Route path="kinds" element={<Navigate to="/notifications" replace />} />
          <Route path="payloads" element={<Navigate to="/notifications" replace />} />
          <Route path="schedules" element={<Navigate to="/notifications" replace />} />
          <Route path="exclusions" element={<Navigate to="/notifications" replace />} />
          <Route path="reload" element={<Navigate to="/" replace />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

function AppContent() {
  const { isReady, needsDevLogin, accessDenied, username, markDevLoginDone, retryLogin } =
    useAuthBootstrap();
  useAxiosInterceptors();

  // После первого успешного входа больше не возвращаемся на LoadingPage при фоновом refetch.
  const hasBootstrappedRef = useRef(false);
  if (isReady && !needsDevLogin && !accessDenied) {
    hasBootstrappedRef.current = true;
  }

  if (needsDevLogin) {
    return <DevAuthGate onSuccess={markDevLoginDone} />;
  }

  if (accessDenied) {
    return <AccessDeniedPage onRetryLogin={retryLogin} />;
  }

  if (!hasBootstrappedRef.current && !isReady) {
    return <LoadingPage isLoading />;
  }

  return (
    <AppErrorBoundary>
      <AppRoutes username={username || ''} />
    </AppErrorBoundary>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ConfigProvider
        locale={ruRU}
        theme={{
          token: {
            fontFamily: 'HeliosCondC, sans-serif',
            borderRadius: 8,
            colorPrimary: '#1677ff',
            colorBorder: '#d9d9d9',
            fontSize: 14,
            colorError: '#ff4d4f',
            colorWarning: '#faad14',
            colorSuccess: '#52c41a',
            colorTextLightSolid: '#ffffff',
            colorTextDisabled: 'rgba(0, 0, 0, 0.65)',
            colorBgContainerDisabled: '#f5f5f5',
          },
          components: {
            Button: {
              dangerColor: '#ff4d07',
              primaryColor: '#ffffff',
              solidTextColor: '#ffffff',
            },
            Select: {
              optionFontSize: 14,
              optionPadding: '6px 12px',
              borderRadius: 8,
            },
            Input: {
              fontSize: 14,
              borderRadius: 8,
            },
            DatePicker: {
              fontSize: 14,
              borderRadius: 8,
            },
            Message: {
              contentBg: '#ffffff',
              contentPadding: '12px 20px',
            },
          },
        }}
      >
        <AntApp
          message={{
            top: 20,
            duration: 3,
            maxCount: 3,
          }}
        >
          <NotifyProvider>
            <AppContent />
          </NotifyProvider>
        </AntApp>
      </ConfigProvider>
    </QueryClientProvider>
  );
}
