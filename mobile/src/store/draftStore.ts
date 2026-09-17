import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import type { ReportDraft } from '@/types';
const emptyDraft = (): ReportDraft => ({ id: `${Date.now()}-${Math.random().toString(36).slice(2)}`, text: '', language: 'en', media: [], updatedAt: new Date().toISOString() });
type State = { draft: ReportDraft; outbox: ReportDraft[]; update: (changes: Partial<ReportDraft>) => void; reset: () => void; queue: () => void; removeQueued: (id: string) => void };
export const useDraftStore = create<State>()(persist((set, get) => ({ draft: emptyDraft(), outbox: [], update: (changes) => set({ draft: { ...get().draft, ...changes, updatedAt: new Date().toISOString() } }), reset: () => set({ draft: emptyDraft() }), queue: () => set({ outbox: [...get().outbox.filter((item) => item.id !== get().draft.id), get().draft], draft: emptyDraft() }), removeQueued: (id) => set({ outbox: get().outbox.filter((item) => item.id !== id) }) }), { name: 'civicpulse.report-drafts', storage: createJSONStorage(() => AsyncStorage) }));
