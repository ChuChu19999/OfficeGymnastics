import { Suspense, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { SideBar, sidebarRoutes } from '@/widgets/SideBar';
import { RouteFallback } from '@/shared/ui/RouteFallback';
import './AppLayout.css';

export interface AppLayoutOutletContext {
  sidebarCollapsed: boolean;
}

interface AppLayoutProps {
  username: string;
}

const AppLayout = ({ username }: AppLayoutProps) => {
  const [minimize, setMinimize] = useState(false);

  const handleMinimizeChange = (value: boolean) => {
    setMinimize(value);
  };

  return (
    <div className="content-wrapper">
      <SideBar routes={sidebarRoutes} username={username} onMinimizeChange={handleMinimizeChange} />
      <Suspense fallback={<RouteFallback />}>
        <Outlet context={{ sidebarCollapsed: minimize } satisfies AppLayoutOutletContext} />
      </Suspense>
    </div>
  );
};

export default AppLayout;
