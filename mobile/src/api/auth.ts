import { apiClient } from './client';
import type { Session } from '@/types';
export interface Credentials { email: string; password: string; displayName?: string; preferredLanguage?: string; }
export const authApi = { login: (data: Credentials) => apiClient.post<Session>('/auth/login', data), register: (data: Credentials) => apiClient.post<Session>('/auth/register', data), me: () => apiClient.get<{ subject: string; roles: string[] }>('/auth/me') };
