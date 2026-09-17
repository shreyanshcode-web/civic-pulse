import { useEffect, useRef } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useNetwork } from '@/hooks/useNetwork';
import { useAuthStore } from '@/store/authStore';
import { useDraftStore } from '@/store/draftStore';
import { uploadMedia } from '@/api/uploads';
import { reportsApi } from '@/api/reports';
export function OutboxSync() { const online = useNetwork(); const session = useAuthStore((state) => state.session); const outbox = useDraftStore((state) => state.outbox); const removeQueued = useDraftStore((state) => state.removeQueued); const busy = useRef(false); const client = useQueryClient(); useEffect(() => { if (!online || !session || !outbox.length || busy.current) return; busy.current = true; void (async () => { for (const draft of outbox) { try { const media = await Promise.all(draft.media.map(uploadMedia)); await reportsApi.create(draft, media); removeQueued(draft.id); } catch { break; } } await client.invalidateQueries({ queryKey: ['my-reports'] }); busy.current = false; })(); }, [online, session, outbox, removeQueued, client]); return null; }
