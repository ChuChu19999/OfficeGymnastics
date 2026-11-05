import type { ReactNode } from 'react';
import { App } from 'antd';
import { bindNotifyMessageApi } from './notify';

/** Связать notify с message из AntApp (theme/context), по документации antd App.useApp. */
export const NotifyProvider = ({ children }: { children: ReactNode }) => {
  const { message } = App.useApp();
  bindNotifyMessageApi(message);
  return children;
};
