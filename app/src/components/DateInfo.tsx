import { View } from 'react-native';
import { A, T } from '@/components/ui';
import { useI18n } from '@/i18n';
import type { Election } from '@/types';

const BASIS = { official: 'dateOfficial', statutory_assumed: 'dateAssumed', unverified: 'dateUnverified' } as const;
const MONTHS = 'January February March April May June July August September October November December'.split(' ');

/** Polling day is a Saturday in every config file (checked by scripts/validate.mjs). */
export const formatDate = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
};

export function DateInfo({ e, source }: { e: Election; source?: boolean }) {
  const { u, iso } = useI18n();
  return (
    <View>
      {e.election_date && <T style={{ fontWeight: '600' }}>{iso(`Saturday ${formatDate(e.election_date)}`)}</T>}
      <T small muted>{e.date_note ? iso(e.date_note) : u(BASIS[e.date_basis])}</T>
      {source && <T small><A href={e.date_source}>{u('dateSource')}</A></T>}
    </View>
  );
}
