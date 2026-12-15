import type { Metadata } from 'expo-router/server';
import { StyleSheet, View } from 'react-native';
import { Countdown, statusOf, useNow } from '@/components/Countdown';
import { DateInfo } from '@/components/DateInfo';
import { Shell } from '@/components/Shell';
import { H, Nav, T } from '@/components/ui';
import { ELECTIONS, SITE } from '@/content';
import { useI18n } from '@/i18n';
import { pageMetadata } from '@/metadata';
import { useTheme } from '@/theme';

export function generateMetadata(): Metadata {
  return pageMetadata('/au', 'Australian elections: party policy comparisons',
    'AI-generated, sourced comparisons of party policies for Australian federal, state and territory elections. Informational and educational.');
}

export default function Hub() {
  const t = useTheme();
  const { u, date, electionName } = useI18n();
  const now = useNow(60000);
  return (
    <Shell home title={u('hubTitle')}>
      <H level={1}>{u('hubTitle')}</H>
      <T muted>{u('hubSub')}</T>
      <View style={s.grid} role="list">
        {ELECTIONS.map((e) => {
          const data = e.providers[SITE.default_provider];
          const status = statusOf(e, now);
          return (
            <View key={e.id} role="listitem" style={[s.card, { backgroundColor: t.card, borderColor: t.line }]}>
              <H level={2} style={s.name}><Nav href={`/au/${e.id}`} style={s.name}>{electionName(e)}</Nav></H>
              {status && <T small style={[s.badge, { borderColor: t.line }]}>{u(status)}</T>}
              <DateInfo e={e} />
              {e.polls_open && <Countdown target={e.polls_open} compact />}
              <T small muted>
                {data ? `${u('aiView')}: ${SITE.providers[SITE.default_provider]} · ${u('updated')}: ${date(data.updated_at)}` : u('notPublished')}
              </T>
            </View>
          );
        })}
      </View>
    </Shell>
  );
}

const s = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12, marginTop: 14 },
  card: { flexGrow: 1, flexShrink: 1, flexBasis: 320, minWidth: 0, borderWidth: 1, borderRadius: 12, padding: 14, gap: 4 },
  name: { fontSize: 18, lineHeight: 26, marginTop: 0, marginBottom: 0 },
  badge: { alignSelf: 'flex-start', borderWidth: 1, borderRadius: 10, paddingHorizontal: 8 },
});
