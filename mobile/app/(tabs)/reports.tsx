import { FlatList, StyleSheet, Text } from 'react-native';
import { router } from 'expo-router';
import { useQuery } from '@tanstack/react-query';
import { reportsApi } from '@/api/reports';
import { ErrorState, LoadingState, Screen } from '@/components/ui';
import { ReportCard } from '@/components/ReportCard';
import { colors } from '@/constants/theme';
export default function Reports() { const query = useQuery({ queryKey: ['my-reports'], queryFn: reportsApi.mine }); if (query.isLoading) return <Screen><LoadingState /></Screen>; if (query.isError) return <Screen><ErrorState message="We couldn't load your reports. Please try again." retry={() => query.refetch()} /></Screen>; return <FlatList style={styles.list} contentContainerStyle={styles.content} data={query.data || []} keyExtractor={(item) => item.id} renderItem={({ item }) => <ReportCard report={item} onPress={() => router.push(`/report/${item.id}`)} />} ListEmptyComponent={<Text style={styles.empty}>You have not submitted a report yet.</Text>} />; }
const styles = StyleSheet.create({ list: { flex: 1, backgroundColor: colors.background }, content: { padding: 16 }, empty: { color: colors.muted, textAlign: 'center', marginTop: 48, fontSize: 16 } });
