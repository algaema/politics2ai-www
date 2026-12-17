import { Redirect } from 'expo-router';
import { Platform } from 'react-native';
import { Home } from '@/components/Home';

// The website: nginx answers / with a 302 to /au, and this covers the dev server. The apps open on the countdown screen.
export default function Index() {
  return Platform.OS === 'web' ? <Redirect href="/au" /> : <Home />;
}
