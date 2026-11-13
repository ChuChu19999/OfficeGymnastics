import { useEffect, useRef, useState } from 'react';
import { Button, Spin } from 'antd';
import { devLoginBlock } from '@/shared/lib/auth';
import { extractErrorMessage } from '@/shared/lib/errors';
import { notify } from '@/shared/lib/notify';
import { authApi, type CurrentUserInfo } from '../../api/auth';
import './DevAuthGate.css';

interface DevAuthGateProps {
  onSuccess: (me: CurrentUserInfo) => void;
}

const DEV_DEFAULTS = {
  preferred_username: 'dev.user',
  full_name: 'Тестовый Пользователь',
  email: 'dev.user@localhost',
  hash_snils: 'e1cee128188b77f382eec32ca80494e6',
  roles: ['admin'],
} as const;

/** DEV: создать BFF cookie-сессию без OIDC (тот же контракт, что в проде). */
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
  const startedRef = useRef(false);

  const issueSession = async () => {
    setIsIssuing(true);
    setErrorMessage(null);
    try {
      await authApi.devLogin({
        preferred_username: DEV_DEFAULTS.preferred_username,
        full_name: DEV_DEFAULTS.full_name,
        email: DEV_DEFAULTS.email,
        hash_snils: DEV_DEFAULTS.hash_snils,
        roles: [...DEV_DEFAULTS.roles],
      });
      // Сразу проверяем, что cookie сессии реально доезжает на /me.
      const me = await authApi.getMe();
      devLoginBlock.clear();
      onSuccessRef.current(me);
    } catch (error: unknown) {
      devLoginBlock.block();
      const message = extractErrorMessage(
        error,
        'Не удалось создать локальную сессию. Проверьте Vite proxy /api и CORS.'
      );
      setErrorMessage(message);
      notify.error(message);
    } finally {
      setIsIssuing(false);
    }
  };

  useEffect(() => {
    if (devLoginBlock.isBlocked() || startedRef.current) {
      return;
    }
    startedRef.current = true;
    void issueSession();
  }, []);

  return (
    <div className="dev-auth-gate">
      <div className="dev-auth-gate__card">
        <h1 className="dev-auth-gate__title">Локальный вход</h1>
        <p className="dev-auth-gate__hint">
          Режим разработки: BFF-сессия ({DEV_DEFAULTS.preferred_username}, роль admin). В продуктиве
          — OIDC через Keycloak, та же cookie-сессия.
        </p>
        <Spin spinning={isIssuing} tip="Создаём сессию…">
          <div className="dev-auth-gate__body">
            {errorMessage && (
              <>
                <p className="dev-auth-gate__error">{errorMessage}</p>
                <Button
                  type="primary"
                  block
                  disabled={isIssuing}
                  onClick={() => {
                    startedRef.current = true;
                    void issueSession();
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
