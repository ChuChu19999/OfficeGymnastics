import { axiosInstance } from '@/shared/config';

export interface TokenGenerationRequest {
  preferred_username: string;
  full_name: string;
  email?: string | null;
  hash_snils: string;
  roles?: string[];
  personnel_number?: string | null;
  department_number?: number | null;
  expires_in_seconds?: number;
}

export interface DevLoginResponse {
  ok: boolean;
}

export interface CurrentUserInfo {
  full_name: string | null;
  email: string | null;
  ad_login: string | null;
  hsnils: string | null;
}

export const authApi = {
  devLogin: async (body: TokenGenerationRequest): Promise<DevLoginResponse> => {
    const response = await axiosInstance.post<DevLoginResponse>('/api/v1/auth/dev-login', body);
    return response.data;
  },
  getMe: async (): Promise<CurrentUserInfo> => {
    const response = await axiosInstance.get<CurrentUserInfo>('/api/v1/me');
    return response.data;
  },
};
