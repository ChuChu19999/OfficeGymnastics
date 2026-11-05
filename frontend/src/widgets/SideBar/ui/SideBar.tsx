import { useRef } from 'react';
import type { ComponentType, Ref } from 'react';
import { BiChevronsRight, BiUser } from 'react-icons/bi';
import { logoImage } from '@/shared/assets';
import type { AnimatedIconHandle } from '@/shared/ui/icons';
import { useSideBar } from '../model/useSideBar';
import '@/shared/ui/icons';
import './SideBar.css';

export type SidebarIconProps = {
  size?: number;
  className?: string;
  ref?: Ref<AnimatedIconHandle>;
};

export type SidebarIconComponent = ComponentType<SidebarIconProps>;

export type SidebarRouteItem = {
  label: string;
  path: string;
  Icon: SidebarIconComponent;
};

interface SideBarProps {
  routes: SidebarRouteItem[];
  username: string;
  onMinimizeChange?: (value: boolean) => void;
}

interface SidebarMenuRowProps {
  Icon: SidebarIconComponent;
  label: string;
  isActive: boolean;
  onClick: () => void;
}

/** Пункт меню: анимация иконки на hover всей строки. */
const SidebarMenuRow = ({ Icon, label, isActive, onClick }: SidebarMenuRowProps) => {
  const iconRef = useRef<AnimatedIconHandle>(null);

  return (
    <button
      type="button"
      className={`${isActive ? 'menu-item-active' : 'menu-item'} item-level-0 menu-item-transition`}
      onClick={onClick}
      onMouseEnter={() => {
        iconRef.current?.startAnimation();
      }}
      onMouseLeave={() => iconRef.current?.stopAnimation()}
    >
      <Icon ref={iconRef} size={20} className="animated-icon" />
      <span className="menu-item-label">{label}</span>
    </button>
  );
};

const SideBar = ({ routes, username, onMinimizeChange }: SideBarProps) => {
  const { minimize, buttonRef, toggleMenu, navigateTo, isRouteActive } = useSideBar({
    routes,
    onMinimizeChange,
  });

  return (
    <div ref={buttonRef} className={`sidebar-wrapper ${minimize ? 'collapsed' : ''}`}>
      <div className="content">
        <div className="logo-container">
          <button
            type="button"
            className="sidebar-logo-button"
            onClick={() => navigateTo('/')}
            aria-label="На главную"
          >
            <img
              src={logoImage}
              alt="Office Notifications"
              className={`sidebar-logo ${minimize ? 'collapsed' : ''}`}
            />
          </button>
        </div>

        <ul className="sidebar">
          {routes.map(item => (
            <li key={item.path} className="sidebar-item">
              <SidebarMenuRow
                Icon={item.Icon}
                label={item.label}
                isActive={isRouteActive(item.path)}
                onClick={() => navigateTo(item.path || '/')}
              />
            </li>
          ))}
        </ul>
      </div>

      <div className="footer">
        <button
          type="button"
          className="arrowButton"
          onClick={toggleMenu}
          aria-label={minimize ? 'Развернуть меню' : 'Свернуть меню'}
        >
          <BiChevronsRight size={25} />
        </button>

        <div className="user">
          <BiUser className="user-icon" size={25} />
          {!minimize && username ? <p className="user-name">{username}</p> : null}
        </div>
      </div>
    </div>
  );
};

export default SideBar;
