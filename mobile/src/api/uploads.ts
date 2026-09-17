import * as FileSystem from 'expo-file-system';
import { apiClient } from './client';
import type { MediaDraft, Upload } from '@/types';
export async function uploadMedia(media: MediaDraft): Promise<Upload> { const info = await FileSystem.getInfoAsync(media.uri, { size: true }); if (!info.exists || !info.size) throw new Error('The selected file is unavailable.'); if (info.size > 25_000_000) throw new Error('This file is too large. Please choose one under 25 MB.'); const form = new FormData(); form.append('file', { uri: media.uri, type: media.mimeType, name: media.name } as unknown as Blob); return apiClient.upload<Upload>('/uploads', form); }
