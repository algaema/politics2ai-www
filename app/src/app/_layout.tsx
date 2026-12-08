import { Slot, Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { Platform } from 'react-native';
import { I18nProvider } from '@/i18n';

export default function Layout() {
  return (
    <I18nProvider>
      <StatusBar style="auto" />
      {Platform.OS === 'web' ? <Slot /> : <Stack screenOptions={{ headerShown: false }} />}
    </I18nProvider>
  );
}
