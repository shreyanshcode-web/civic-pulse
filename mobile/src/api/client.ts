import { useAuthStore } from '@/store/authStore';

const baseUrl = (process.env.EXPO_PUBLIC_API_BASE_URL || 'http://10.0.2.2:8000/api/v1').replace(/\/$/, '');
export class ApiError extends Error { constructor(public code: string, message: string, public requestId?: string, public status?: number) { super(message); } }
type Envelope<T> = { data: T; meta: { request_id?: string } };
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = useAuthStore.getState().session?.accessToken;
  let response: Response;
  try { response = await fetch(`${baseUrl}${path}`, { ...init, headers: { Accept: 'application/json', ...(init.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers } }); }
  catch { throw new ApiError('NETWORK_ERROR', "We couldn't connect. Your report is still saved on this device."); }
  const body = await response.json().catch(() => ({})) as { error?: { code?: string; message?: string; request_id?: string } } & Partial<Envelope<T>>;
  if (!response.ok || !body.data) throw new ApiError(body.error?.code || `HTTP_${response.status}`, body.error?.message || 'Something went wrong on our side. Please try again later.', body.error?.request_id, response.status);
  return body.data;
}
export const apiClient = { get: <T>(path: string) => request<T>(path), post: <T>(path: string, body: unknown) => request<T>(path, { method: 'POST', body: JSON.stringify(body) }), upload: <T>(path: string, data: FormData) => request<T>(path, { method: 'POST', body: data }) };
