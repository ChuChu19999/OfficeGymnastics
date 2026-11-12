import { CircleHelpIcon, HomeIcon, TagsAntdIcon, UsersAntdIcon } from '@/shared/ui/icons';
import type { SidebarRouteItem } from '../ui/SideBar';

export const sidebarRoutes: SidebarRouteItem[] = [
  {
    label: 'Главная',
    path: '/',
    Icon: HomeIcon,
  },
  {
    label: 'Уведомления',
    path: '/notifications',
    Icon: TagsAntdIcon,
  },
  {
    label: 'Пользователи',
    path: '/registrations',
    Icon: UsersAntdIcon,
  },
  {
    label: 'Помощь',
    path: '/help',
    Icon: CircleHelpIcon,
  },
];
