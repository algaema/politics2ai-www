import { Pressable, StyleSheet, View } from 'react-native';
import { Countdown, statusOf, useNow } from '@/components/Countdown';
import { DateInfo } from '@/components/DateInfo';
import { Shell } from '@/components/Shell';
import { H, Nav, T } from '@/components/ui';
import { useI18n } from '@/i18n';
import { useElections } from '@/live';
import { canRemind, useReminders } from '@/reminders';
import { useTheme } from '@/theme';
import type { Election } from '@/types';

const opens = (e: Election) => (e.polls_open ? Date.parse(e.polls_open) : Infinity);

function Remind({ e, on, toggle }: { e: Election; on: boolean; toggle: () => void }) {
  const t = useTheme();
  const { u } = useI18n();
  if (!canRemind(e)) return null;
  return (
    <Pressable
      onPress={toggle}
      role="switch"
      aria-checked={on}
      style={[s.remind, { borderColor: on ? t.link : t.line, backgroundColor: on ? t.link : 'transparent' }]}
    >
      <T small style={{ color: on ? t.bg : t.link, fontWeight: '600' }}>{on ? u('reminding') : u('remind')}</T>
    </Pressable>
  );
}

/** The apps' first screen: the next election's countdown, then every election, each linking to its comparison. */
export function Home() {
  const t = useTheme();
  const { u, electionName } = useI18n();
  const now = useNow();
  const elections = useElections();
  const reminders = useReminders(elections);
  const ahead = [...elections].filter((e) => now === null || opens(e) > now).sort((a, b) => opens(a) - opens(b));
  const next = ahead[0];
  const rest = [...elections].sort((a, b) => opens(a) - opens(b)).filter((e) => e !== next);

  const card = (e: Election, big: boolean) => {
    const status = statusOf(e, now);
    return (
      <View key={e.id} role="listitem" style={[s.card, { backgroundColor: t.card, borderColor: t.line }]}>
        <H level={2} style={big ? s.bigName : s.name}>{electionName(e)}</H>
        {status && <T small style={[s.badge, { borderColor: t.line }]}>{u(status)}</T>}
        <DateInfo e={e} />
        {e.polls_open && <Countdown target={e.polls_open} compact={!big} />}
        <View style={s.row}>
          <Remind e={e} on={reminders.on(e.id)} toggle={() => reminders.toggle(e.id)} />
          <Nav href={`/au/${e.id}`}>{u('comparison')}</Nav>
        </View>
      </View>
    );
  };

  return (
    <Shell home title={u('hubTitle')}>
      <H level={1}>{u('hubTitle')}</H>
      {reminders.denied && <T small style={{ color: t.warn }}>{u('remindDenied')}</T>}
      {next && (
        <>
          <H level={2} style={s.section}>{u('nextElection')}</H>
          <View role="list">{card(next, true)}</View>
        </>
      )}
      <H level={2} style={s.section}>{u('allElections')}</H>
      <View role="list" style={s.list}>{rest.map((e) => card(e, false))}</View>
    </Shell>
  );
}

const s = StyleSheet.create({
  section: { marginTop: 16, marginBottom: 8, fontSize: 15, textTransform: 'uppercase', letterSpacing: 0.5 },
  list: { gap: 12 },
  card: { borderWidth: 1, borderRadius: 12, padding: 14, gap: 4 },
  name: { fontSize: 18, lineHeight: 26, marginTop: 0, marginBottom: 0 },
  bigName: { fontSize: 24, lineHeight: 32, marginTop: 0, marginBottom: 0 },
  badge: { alignSelf: 'flex-start', borderWidth: 1, borderRadius: 10, paddingHorizontal: 8 },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 16, marginTop: 6 },
  remind: { borderWidth: 1, borderRadius: 16, paddingHorizontal: 12, paddingVertical: 6 },
});
