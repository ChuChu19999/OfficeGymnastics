import { useOutletContext } from 'react-router-dom';
import { loadComputerOperatorAnimation } from '@/shared/assets';
import { APP_VERSION } from '@/shared/config';
import { Bubble } from '@/shared/ui/Bubble';
import { Layout } from '@/shared/ui/Layout';
import { LottieAnimation } from '@/shared/ui/LottieAnimation';
import './HomePage.css';

type HomePageLayoutContext = {
  sidebarCollapsed: boolean;
};

const HomePage = () => {
  const { sidebarCollapsed } = useOutletContext<HomePageLayoutContext>();

  return (
    <div className="main-page-wrapper">
      <Layout title="Главная">
        <div
          className={`main-page-container ${sidebarCollapsed ? 'sidebar-collapsed' : 'sidebar-expanded'}`}
        >
          <div className="welcome-content">
            <div className="welcome-text-content">
              <div className="welcome-bubbles">
                <Bubble text={`Версия ${APP_VERSION}`} color="#1677ff" textColor="#fff" />
              </div>
              <h1 className="welcome-title">Сервис уведомлений</h1>
            </div>
            <div className="welcome-animation">
              <div className="animation-wrapper">
                <LottieAnimation
                  loadAnimation={loadComputerOperatorAnimation}
                  className="lottie-player"
                />
              </div>
            </div>
          </div>
        </div>
      </Layout>
    </div>
  );
};

export default HomePage;
