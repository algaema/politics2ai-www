import { Link, type Href } from 'expo-router';
import type { ReactNode } from 'react';
import { Linking, Platform, StyleSheet, Text, View, type StyleProp, type TextProps, type TextStyle } from 'react-native';
import { useTheme } from '@/theme';

const WEB = Platform.OS === 'web';

export function T({ muted, small, style, ...p }: TextProps & { muted?: boolean; small?: boolean }) {
  const t = useTheme();
  return <Text {...p} style={[s.text, small && s.small, { color: muted ? t.mut : t.fg }, style]} />;
}

export function H({ level, children, style }: { level: 1 | 2 | 3; children: ReactNode; style?: StyleProp<TextStyle> }) {
  const t = useTheme();
  return (
    <Text role="heading" aria-level={level} style={[level === 1 ? s.h1 : level === 2 ? s.h2 : s.h3, { color: t.fg }, style]}>
      {children}
    </Text>
  );
}

/** External, mailto or #anchor link. A real <a href> on the web, so it works without JavaScript. */
export function A({ href, children, style, label }: { href: string; children: ReactNode; style?: StyleProp<TextStyle>; label?: string }) {
  const t = useTheme();
  const web = { href, hrefAttrs: href.startsWith('http') ? { rel: 'noopener' } : undefined } as object;
  const native = { onPress: () => Linking.openURL(href), accessibilityRole: 'link' as const };
  return (
    <Text {...(WEB ? web : native)} aria-label={label} style={[{ color: t.link, textDecorationLine: href.startsWith('#') ? 'none' : 'underline' }, style]}>
      {children}
    </Text>
  );
}

export function Nav({ href, children, style }: { href: Href; children: ReactNode; style?: StyleProp<TextStyle> }) {
  const t = useTheme();
  return (
    <Link href={href} style={[s.text, { color: t.link }, style]}>
      {children}
    </Link>
  );
}

export function Note({ colour, children }: { colour: string; children: ReactNode }) {
  const t = useTheme();
  return <View style={[s.note, { backgroundColor: t.card, borderStartColor: colour }]}>{children}</View>;
}

const s = StyleSheet.create({
  text: { fontSize: 15, lineHeight: 23 },
  small: { fontSize: 13, lineHeight: 20 },
  h1: { fontSize: 27, lineHeight: 35, fontWeight: '700', marginTop: 8, marginBottom: 4 },
  h2: { fontSize: 19, lineHeight: 27, fontWeight: '700', marginTop: 20, marginBottom: 8 },
  h3: { fontSize: 15, lineHeight: 23, fontWeight: '700', marginBottom: 4 },
  note: { borderStartWidth: 5, borderRadius: 6, paddingVertical: 10, paddingHorizontal: 14, marginVertical: 6 },
});
