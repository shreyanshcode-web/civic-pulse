import { Stack, useRouter, useSegments } from 'expo-router';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { useEffect } from 'react';
import { useAuthStore } from '@/store/authStore';
import { OutboxSync } from '@/components/OutboxSync';
const queryClient = new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 30_000 } } });
function Gate() { const router = useRouter(); const segments = useSegments(); const { session, hydrated, restore } = useAuthStore(); useEffect(() => { void restore(); }, [restore]); useEffect(() => { if (!hydrated) return; const inAuth = segments[0] === '(auth)'; const inOnboarding = segments[0] === 'onboarding'; if (!session && !inAuth && !inOnboarding) router.replace('/onboarding'); if (session && (inAuth || inOnboarding)) router.replace('/(tabs)/home'); }, [hydrated, session, segments, router]); return <Stack screenOptions={{ headerStyle: { backgroundColor: '#103D5B' }, headerTintColor: '#fff', headerTitleStyle: { fontWeight: '700' } }}><Stack.Screen name="index" options={{ headerShown: false }} /><Stack.Screen name="onboarding" options={{ headerShown: false }} /><Stack.Screen name="(auth)" options={{ headerShown: false }} /><Stack.Screen name="(tabs)" options={{ headerShown: false }} /><Stack.Screen name="report/create" options={{ title: 'Report an issue', presentation: 'card' }} /><Stack.Screen name="report/[id]" options={{ title: 'Report status' }} /><Stack.Screen name="privacy" options={{ title: 'Your privacy' }} /></Stack>; }
export default function RootLayout() { return <SafeAreaProvider><QueryClientProvider client={queryClient}><OutboxSync /><Gate /></QueryClientProvider></SafeAreaProvider>; }
