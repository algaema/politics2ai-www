import { Redirect } from 'expo-router';

// nginx answers / with a 302 to /au; this covers the apps and the dev server.
export default function Index() {
  return <Redirect href="/au" />;
}
