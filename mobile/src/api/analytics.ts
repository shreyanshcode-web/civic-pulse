import { apiClient } from './client';
import type { Hotspot, Overview } from '@/types';
export const analyticsApi = { hotspots: () => apiClient.get<Hotspot[]>('/hotspots').catch(() => []), overview: () => apiClient.get<Overview>('/analytics/overview').catch(() => null) };
