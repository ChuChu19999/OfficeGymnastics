import type { ErrorInfo, ReactNode } from 'react';
import { loadMainLoadingAnimation } from '@/shared/assets';
import { ErrorCard } from '@/shared/ui/ErrorCard';
import { ReactErrorBoundary } from '@/shared/ui/ReactErrorBoundary';

interface AppErrorBoundaryProps {
  children: ReactNode;
}

const handleRenderError = (error: Error, errorInfo: ErrorInfo) => {
  console.error(error, errorInfo);
};

/** Перехватывает ошибки рендера без отправки в мониторинг. */
export const AppErrorBoundary = ({ children }: AppErrorBoundaryProps) => {
  return (
    <ReactErrorBoundary
      onError={handleRenderError}
      fallback={
        <ErrorCard
          title="Ошибка интерфейса"
          text="Произошла ошибка отображения страницы. Обновите страницу."
          loadAnimation={loadMainLoadingAnimation}
        />
      }
    >
      {children}
    </ReactErrorBoundary>
  );
};
