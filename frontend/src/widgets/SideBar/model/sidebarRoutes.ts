import { CircleHelpIcon, HomeIcon, TagsAntdIcon } from '@/shared/ui/icons';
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
    label: 'Помощь',
    path: '/help',
    Icon: CircleHelpIcon,
  },
];
