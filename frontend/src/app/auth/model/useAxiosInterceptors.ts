import { useEffect } from 'react';
import { setupAuthInterceptors } from './setupAuthInterceptors';

/** Совместимость: interceptor ставится сразу при импорте модуля setup. */
export const useAxiosInterceptors = () => {
  useEffect(() => {
    setupAuthInterceptors();
  }, []);
};
