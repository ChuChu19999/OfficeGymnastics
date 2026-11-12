import { TagsOutlined, TeamOutlined } from '@ant-design/icons';
import { createAnimatedAntdIcon } from './CreateAnimatedAntdIcon';

/** Виды уведомлений — Antd Tags с анимацией. */
export const TagsAntdIcon = createAnimatedAntdIcon({
  displayName: 'TagsAntdIcon',
  Icon: TagsOutlined,
  variants: {
    normal: { scale: 1, y: 0 },
    animate: {
      scale: [1, 1.1, 1],
      y: [0, -2, 0],
      transition: { duration: 0.4, ease: 'easeInOut' },
    },
  },
});

/** Зарегистрированные пользователи — Antd Team с анимацией. */
export const UsersAntdIcon = createAnimatedAntdIcon({
  displayName: 'UsersAntdIcon',
  Icon: TeamOutlined,
  variants: {
    normal: { scale: 1, y: 0 },
    animate: {
      scale: [1, 1.1, 1],
      y: [0, -2, 0],
      transition: { duration: 0.4, ease: 'easeInOut' },
    },
  },
});
