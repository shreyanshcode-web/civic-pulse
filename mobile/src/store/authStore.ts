import * as SecureStore from 'expo-secure-store';
import { create } from 'zustand';
import type { Session } from '@/types';
const KEY = 'civicpulse.session';
type State = { session: Session | null; hydrated: boolean; restore: () => Promise<void>; setSession: (session: Session) => Promise<void>; signOut: () => Promise<void> };
export const useAuthStore = create<State>((set) => ({ session: null, hydrated: false, restore: async () => { const raw = await SecureStore.getItemAsync(KEY); set({ session: raw ? JSON.parse(raw) as Session : null, hydrated: true }); }, setSession: async (session) => { await SecureStore.setItemAsync(KEY, JSON.stringify(session)); set({ session }); }, signOut: async () => { await SecureStore.deleteItemAsync(KEY); set({ session: null }); } }));
