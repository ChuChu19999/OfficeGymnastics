import { useCallback, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import type { SidebarRouteItem } from '../ui/SideBar';

type UseSideBarParams = {
  routes: SidebarRouteItem[];
  onMinimizeChange?: (value: boolean) => void;
};

/** Оркестрация сайдбара: свернутость, навигация, активный пункт. */
export const useSideBar = ({ routes, onMinimizeChange }: UseSideBarParams) => {
  const [minimize, setMinimize] = useState(false);
  const buttonRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const location = useLocation();

  const toggleMenu = () => {
    const newMinimize = !minimize;
    setMinimize(newMinimize);
    onMinimizeChange?.(newMinimize);
  };

  const navigateTo = useCallback(
    (targetPath: string) => {
      void navigate({ pathname: targetPath }, { replace: true });
    },
    [navigate]
  );

  const isRouteActive = (routePath: string) => {
    if (routePath === '/') {
      return location.pathname === '/';
    }
    return location.pathname === routePath || location.pathname.startsWith(`${routePath}/`);
  };

  return {
    minimize,
    buttonRef,
    routes,
    toggleMenu,
    navigateTo,
    isRouteActive,
  };
};
