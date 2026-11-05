import Keycloak from 'keycloak-js';
import { KEYCLOAK_URL, KEYCLOAK_REALM, KEYCLOAK_CLIENT_ID } from '../../config';

if (!KEYCLOAK_URL || !KEYCLOAK_REALM || !KEYCLOAK_CLIENT_ID) {
  throw new Error(
    'Keycloak configuration is missing. Please set VITE_KEYCLOAK_URL, VITE_KEYCLOAK_REALM, and VITE_KEYCLOAK_CLIENT_ID in your .env file.'
  );
}

const keycloak = new Keycloak({
  realm: KEYCLOAK_REALM,
  url: KEYCLOAK_URL,
  clientId: KEYCLOAK_CLIENT_ID,
});

let keycloakInitialized = false;
let tokenRefreshInterval: ReturnType<typeof setInterval> | null = null;
let usingMockAuth = false;

// ВРЕМЕННО: mock-профиль, если Keycloak недоступен.
const MOCK_TOKEN_PARSED = {
  fullName: 'Тестовый Пользователь',
  hashSnils: 'e1cee128188b77f382eec32ca80494e6',
  preferred_username: 'test.user',
};

// ВРЕМЕННО: функция для подстановки данных пользователя в токен
const injectMockData = () => {
  if (keycloak.tokenParsed) {
    keycloak.tokenParsed.hashSnils = 'e1cee128188b77f382eec32ca80494e6';
  }
};

const KeycloakService = {
  init: async () => {
    if (keycloakInitialized) {
      return usingMockAuth ? MOCK_TOKEN_PARSED : keycloak.tokenParsed;
    }

    let authenticated = false;
    try {
      authenticated = await keycloak.init({
        onLoad: 'check-sso',
        silentCheckSsoRedirectUri: window.location.origin + '/silent-check-sso.html',
      });
    } catch (error) {
      // Keycloak не резолвится / недоступен — работаем на mock, env при этом остаётся боевым.
      console.warn('Keycloak недоступен, используется mock-авторизация:', error);
      keycloakInitialized = true;
      usingMockAuth = true;
      return MOCK_TOKEN_PARSED;
    }

    if (authenticated) {
      keycloakInitialized = true;
      injectMockData();
      const parsedToken = keycloak.tokenParsed;

      keycloak.onTokenExpired = () => {
        void KeycloakService.updateToken(30)
          .then(() => {
            injectMockData();
          })
          .catch(err => {
            console.error('Не удалось обновить токен, повторная аутентификация:', err);
            void keycloak.login();
          });
      };

      KeycloakService.startTokenRefresh();

      return parsedToken;
    }

    void keycloak.login();
    throw new Error('Не удалось провести аутентификацию.');
  },

  login: () => {
    if (usingMockAuth) {
      return;
    }
    void keycloak.login();
  },

  logout: () => {
    if (usingMockAuth) {
      return;
    }
    KeycloakService.stopTokenRefresh();
    void keycloak.logout();
  },

  getToken: () => {
    if (usingMockAuth) {
      return undefined;
    }
    return keycloak.token;
  },

  getRefreshToken: () => {
    if (usingMockAuth) {
      return undefined;
    }
    return keycloak.refreshToken;
  },

  updateToken: async (minValidity: number) => {
    if (usingMockAuth) {
      return false;
    }
    if (!keycloak.token) {
      throw new Error('Unable to update token, no token available');
    }
    const result = await keycloak.updateToken(minValidity);
    injectMockData();
    return result;
  },

  isTokenExpired: (expiredTime: number) => {
    if (usingMockAuth) {
      return false;
    }
    return keycloak.isTokenExpired(expiredTime);
  },

  getUsername: (): string | undefined => {
    if (usingMockAuth) {
      return MOCK_TOKEN_PARSED.fullName;
    }
    const parsed = keycloak.tokenParsed as { fullName?: unknown } | undefined;
    return typeof parsed?.fullName === 'string' ? parsed.fullName : undefined;
  },

  startTokenRefresh: () => {
    if (usingMockAuth) {
      return;
    }
    if (tokenRefreshInterval) {
      clearInterval(tokenRefreshInterval);
    }

    tokenRefreshInterval = setInterval(() => {
      try {
        const isExpired = keycloak.isTokenExpired(30);
        if (isExpired) {
          void KeycloakService.updateToken(30)
            .then(() => {
              injectMockData();
            })
            .catch(error => {
              console.error('Ошибка при проверке/обновлении токена:', error);
              void keycloak.login();
            });
        }
      } catch (error) {
        console.error('Ошибка при проверке/обновлении токена:', error);
        void keycloak.login();
      }
    }, 60000);
  },

  stopTokenRefresh: () => {
    if (tokenRefreshInterval) {
      clearInterval(tokenRefreshInterval);
      tokenRefreshInterval = null;
    }
  },
};

export default KeycloakService;
