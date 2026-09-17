import { Tabs } from 'expo-router';
import { colors } from '@/constants/theme';
export default function TabsLayout() { return <Tabs screenOptions={{ headerStyle: { backgroundColor: colors.navy }, headerTintColor: '#fff', tabBarActiveTintColor: colors.navy, tabBarLabelStyle: { fontSize: 12, fontWeight: '600' } }}><Tabs.Screen name="home" options={{ title: 'Home' }} /><Tabs.Screen name="reports" options={{ title: 'My reports' }} /><Tabs.Screen name="nearby" options={{ title: 'Nearby' }} /><Tabs.Screen name="profile" options={{ title: 'Profile' }} /></Tabs>; }
