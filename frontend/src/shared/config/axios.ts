import axios from 'axios';
import { toDisplayString } from '../lib/formatting';
import { API_URL, isLocalDev } from './process';

const paramsSerializer = (params: Record<string, unknown>) => {
  const searchParams = new URLSearchParams();
  Object.keys(params).forEach(key => {
    const value = params[key];
    if (Array.isArray(value)) {
      value.forEach(item => {
        searchParams.append(key, toDisplayString(item));
      });
    } else if (value !== null && value !== undefined) {
      searchParams.append(key, toDisplayString(value));
    }
  });
  return searchParams.toString();
};

const prodApiClient = axios.create({
  baseURL: API_URL,
  withCredentials: true,
  paramsSerializer,
});

const devApiClient = axios.create({
  baseURL: API_URL,
  paramsSerializer,
});

export const axiosInstance = isLocalDev ? devApiClient : prodApiClient;
