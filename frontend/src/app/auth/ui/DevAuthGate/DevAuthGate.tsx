import { useEffect, useRef, useState } from 'react';
import { Button, Spin } from 'antd';
import { devLoginBlock, tokenStorage } from '@/shared/lib/auth';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';
import { authApi } from '../../api/auth';
import './DevAuthGate.css';

interface DevAuthGateProps {
  onSuccess: () => void;
}

const DEV_DEFAULTS = {
  preferred_username: 'dev.user',
  full_name: 'Тестовый Пользователь',
  email: 'dev.user@localhost',
  hash_snils: 'e1cee128188b77f382eec32ca80494e6',
  roles: ['admin'],
} as const;

/** Автовыпуск самописного JWT с дефолтами для локальной разработки (VITE_DEV=3). */
const DevAuthGate = ({ onSuccess }: DevAuthGateProps) => {
  const blockedOnMount = devLoginBlock.isBlocked();
  const [errorMessage, setErrorMessage] = useState<string | null>(
    blockedOnMount
      ? 'Автоматический вход остановлен после ошибки авторизации. Нажмите «Повторить».'
      : null
  );
  const [isIssuing, setIsIssuing] = useState(!blockedOnMount);
  const onSuccessRef = useRef(onSuccess);
  onSuccessRef.current = onSuccess;

  const issueToken = async () => {
    setIsIssuing(true);
    setErrorMessage(null);
    try {
      const response = await authApi.generateToken({
        preferred_username: DEV_DEFAULTS.preferred_username,
        full_name: DEV_DEFAULTS.full_name,
        email: DEV_DEFAULTS.email,
        hash_snils: DEV_DEFAULTS.hash_snils,
        roles: [...DEV_DEFAULTS.roles],
      });
      tokenStorage.set(response.access_token);
      devLoginBlock.clear();
      onSuccessRef.current();
    } catch (error: unknown) {
      const message = extractErrorMessage(error, 'Не удалось выпустить локальный токен.');
      setErrorMessage(message);
      notify.error(message);
    } finally {
      setIsIssuing(false);
    }
  };

  useEffect(() => {
    if (devLoginBlock.isBlocked()) {
      return;
    }
    void issueToken();
  }, []);

  return (
    <div className="dev-auth-gate">
      <div className="dev-auth-gate__card">
        <h1 className="dev-auth-gate__title">Локальный вход</h1>
        <p className="dev-auth-gate__hint">
          Режим разработки: самописный JWT ({DEV_DEFAULTS.preferred_username}, роль admin). В
          продуктиве (app.gdu.ru) — session cookie через Auth Service.
        </p>
        <Spin spinning={isIssuing} tip="Выпускаем токен…">
          <div className="dev-auth-gate__body">
            {errorMessage && (
              <>
                <p className="dev-auth-gate__error">{errorMessage}</p>
                <Button
                  type="primary"
                  block
                  disabled={isIssuing}
                  onClick={() => {
                    void issueToken();
                  }}
                >
                  Повторить
                </Button>
              </>
            )}
          </div>
        </Spin>
      </div>
    </div>
  );
};

export default DevAuthGate;
