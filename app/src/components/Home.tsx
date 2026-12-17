import { Pressable, StyleSheet, View } from 'react-native';
import { statusOf, useNow } from '@/components/Countdown';
import { FlapCountdown, FlapDays } from '@/components/Flap';
import { Shell } from '@/components/Shell';
import { H, Nav, T } from '@/components/ui';
import { useI18n } from '@/i18n';
import { useElections } from '@/live';
import { canRemind, useReminders } from '@/reminders';
import { useTheme } from '@/theme';
import type { Election } from '@/types';

const opens = (e: Election) => (e.polls_open ? Date.parse(e.polls_open) : Infinity);
const BASIS = { official: 'dateOfficial', statutory_assumed: 'dateAssumed', unverified: 'dateUnverified' } as const;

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

/** The apps' first screen: the next election's split-flap countdown, then the other elections in two columns. Each
 *  election's name links to its party policy comparison. The statements are at the bottom of this screen. */
export function Home() {
  const t = useTheme();
  const { u, date, electionName, dateNote } = useI18n();
  const now = useNow();
  const elections = useElections();
  const reminders = useReminders(elections);
  const next = [...elections].filter((e) => now === null || opens(e) > now).sort((a, b) => opens(a) - opens(b))[0];
  const rest = [...elections].sort((a, b) => opens(a) - opens(b)).filter((e) => e !== next);
  const box = { backgroundColor: t.card, borderColor: t.line };
  const Tag = ({ e }: { e: Election }) => {
    const status = statusOf(e, now);
    return status ? <T small style={[s.badge, { borderColor: t.line }]}>{u(status)}</T> : null;
  };

  return (
    <Shell home title={u('homeTitle')} notesLast>
      <H level={1}>{u('homeTitle')}</H>
      {reminders.denied && <T small style={{ color: t.warn }}>{u('remindDenied')}</T>}
      {next && (
        <View style={[s.card, s.hero, box]}>
          {next.polls_open && <FlapCountdown target={next.polls_open} now={now} />}
          <H level={2} style={s.bigName}><Nav href={`/au/${next.id}`} style={s.bigName}>{electionName(next)}</Nav></H>
          <Tag e={next} />
          {next.election_date && <T style={s.strong}>{date(next.election_date, true)}</T>}
          <T small muted>{dateNote(next) ?? u(BASIS[next.date_basis])}</T>
          <View style={s.row}><Remind e={next} on={reminders.on(next.id)} toggle={() => reminders.toggle(next.id)} /></View>
        </View>
      )}
      <H level={2} style={s.section}>{u('allElections')}</H>
      <View role="list" style={s.grid}>
        {rest.map((e) => (
          <View key={e.id} role="listitem" style={[s.card, s.cell, box]}>
            <H level={3} style={s.name}><Nav href={`/au/${e.id}`} style={s.name}>{electionName(e)}</Nav></H>
            <Tag e={e} />
            {e.election_date && <T small style={s.strong}>{date(e.election_date)}</T>}
            <T small muted>{u(BASIS[e.date_basis])}</T>
            {e.polls_open && <FlapDays target={e.polls_open} now={now} />}
            <Remind e={e} on={reminders.on(e.id)} toggle={() => reminders.toggle(e.id)} />
          </View>
        ))}
      </View>
    </Shell>
  );
}

const s = StyleSheet.create({
  section: { marginTop: 20, marginBottom: 8, fontSize: 15, textTransform: 'uppercase', letterSpacing: 0.5 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 10 },
  card: { borderWidth: 1, borderRadius: 12, padding: 12, gap: 4 },
  hero: { padding: 16, marginTop: 8 },
  cell: { width: '48.5%' },
  name: { fontSize: 16, lineHeight: 22, marginTop: 0, marginBottom: 0 },
  bigName: { fontSize: 22, lineHeight: 30, marginTop: 4, marginBottom: 0 },
  strong: { fontWeight: '600' },
  badge: { alignSelf: 'flex-start', borderWidth: 1, borderRadius: 10, paddingHorizontal: 8 },
  row: { flexDirection: 'row', marginTop: 6 },
  remind: { alignSelf: 'flex-start', borderWidth: 1, borderRadius: 16, paddingHorizontal: 12, paddingVertical: 6, marginTop: 4 },
});
