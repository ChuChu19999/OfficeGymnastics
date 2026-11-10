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

export interface TokenGenerationResponse {
  access_token: string;
}

export interface CurrentUserInfo {
  full_name: string | null;
  email: string | null;
  ad_login: string | null;
  hsnils: string | null;
}

export const authApi = {
  generateToken: async (body: TokenGenerationRequest): Promise<TokenGenerationResponse> => {
    const response = await axiosInstance.post<TokenGenerationResponse>(
      '/api/v1/auth/generate-token/',
      body
    );
    return response.data;
  },
  getMe: async (): Promise<CurrentUserInfo> => {
    const response = await axiosInstance.get<CurrentUserInfo>('/api/v1/me');
    return response.data;
  },
};
