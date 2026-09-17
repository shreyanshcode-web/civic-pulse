import { StyleSheet, Text, View } from 'react-native';
import type { LocationInput } from '@/types';
import { colors } from '@/constants/theme';

/** Native builds use the interactive MapView implementation. Web keeps the
 * manual locality input in the report form, avoiding a proprietary map key. */
export function LocationPicker({ location }: { location?: LocationInput; onChange: (location: LocationInput) => void }) {
  const coordinates = location?.latitude !== undefined && location?.longitude !== undefined ? `${location.latitude.toFixed(5)}, ${location.longitude.toFixed(5)}` : 'No map pin selected';
  return <View accessibilityLabel="Location selection is available through GPS or the manual locality field" style={styles.notice}><Text style={styles.title}>Location selection</Text><Text style={styles.copy}>Use “Add location” to use GPS, or enter a village, ward, district, or landmark above. {coordinates}</Text></View>;
}
const styles = StyleSheet.create({ notice: { marginTop: 12, padding: 12, borderRadius: 12, borderWidth: 1, borderColor: colors.border, backgroundColor: '#fff' }, title: { color: colors.text, fontWeight: '700' }, copy: { color: colors.muted, lineHeight: 19, marginTop: 4 } });
