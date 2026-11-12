import { loadComputerOperatorAnimation } from '@/shared/assets';
import { Button } from '@/shared/ui/Button';
import { ErrorCard } from '@/shared/ui/ErrorCard';
import './AccessDeniedPage.css';

interface AccessDeniedPageProps {
  onRetryLogin?: () => void;
}

const AccessDeniedPage = ({ onRetryLogin }: AccessDeniedPageProps) => (
  <div className="access-denied-page">
    <ErrorCard
      title="Отказ в доступе"
      text="Вам отказано в доступе"
      loadAnimation={loadComputerOperatorAnimation}
    />
    {onRetryLogin ? (
      <div className="access-denied-page__actions">
        <Button type="primary" onClick={onRetryLogin}>
          Повторить вход
        </Button>
      </div>
    ) : null}
  </div>
);

export default AccessDeniedPage;
