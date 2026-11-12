import { lazyNamedPage } from '@/shared/lib/lazy';

export const HomePage = lazyNamedPage(() => import('@/pages/HomePage'), 'HomePage');
export const NotificationsPage = lazyNamedPage(
  () => import('@/pages/NotificationsPage'),
  'NotificationsPage'
);
export const RegistrationsPage = lazyNamedPage(
  () => import('@/pages/RegistrationsPage'),
  'RegistrationsPage'
);
export const HelpPage = lazyNamedPage(() => import('@/pages/HelpPage'), 'HelpPage');
export const NotFoundPage = lazyNamedPage(() => import('@/pages/NotFoundPage'), 'NotFoundPage');
