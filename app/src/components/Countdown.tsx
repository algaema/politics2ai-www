import { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme';
import type { Election } from '@/types';

/** null until mounted, so static HTML never contains a stale time. */
export function useNow(every = 1000) {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    setNow(Date.now());
    const id = setInterval(() => setNow(Date.now()), every);
    return () => clearInterval(id);
  }, [every]);
  return now;
}

const POLLING_HOURS = 10; // 8am to 6pm
/** "Upcoming" only within 3 months (91 days, as in pipeline/plan.py) of polls opening. */
const UPCOMING_DAYS = 91;
/** Only for a confirmed or called date: an assumed or unset date gets no status. None before mount (now null),
 *  since the static HTML can't know how far away polling day is. */
export function statusOf(e: Election, now: number | null): 'upcoming' | 'in_progress' | 'concluded' | null {
  if (e.date_basis !== 'official' || !e.polls_open || now === null) return null;
  const open = Date.parse(e.polls_open);
  if (now < open) return open - now <= UPCOMING_DAYS * 86400e3 ? 'upcoming' : null;
  return now < open + POLLING_HOURS * 3600e3 ? 'in_progress' : 'concluded';
}

export function Countdown({ target, compact }: { target: string; compact?: boolean }) {
  const t = useTheme();
  const { u } = useI18n();
  const now = useNow();
  const left = now === null ? null : Math.max(0, Math.floor((Date.parse(target) - now) / 1000));
  const pad = (n: number) => String(n).padStart(2, '0');
  const parts: [string, string][] = [
    [left === null ? '–' : String(Math.floor(left / 86400)), u('ud')],
    [left === null ? '–' : pad(Math.floor((left % 86400) / 3600)), u('uh')],
    [left === null ? '–' : pad(Math.floor((left % 3600) / 60)), u('um')],
    [left === null ? '–' : pad(left % 60), u('us')],
  ];
  return (
    <View style={s.row} role="timer" aria-live="off">
      {parts.map(([n, label], i) => (
        <View key={i} style={[s.box, compact && s.compact, { borderColor: t.line, backgroundColor: t.bg }]}>
          <Text style={[compact ? s.numSmall : s.num, { color: t.fg }]}>{n}</Text>
          <Text style={[s.label, { color: t.mut }]}>{label}</Text>
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 },
  box: { minWidth: 72, alignItems: 'center', borderWidth: 1, borderRadius: 10, paddingVertical: 8, paddingHorizontal: 6 },
  compact: { minWidth: 54, paddingVertical: 4 },
  num: { fontSize: 28, fontWeight: '700', fontVariant: ['tabular-nums'] },
  numSmall: { fontSize: 18, fontWeight: '700', fontVariant: ['tabular-nums'] },
  label: { fontSize: 11 },
});
