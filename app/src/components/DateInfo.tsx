import { View } from 'react-native';
import { A, T } from '@/components/ui';
import { useI18n } from '@/i18n';
import type { Election } from '@/types';

const BASIS = { official: 'dateOfficial', statutory_assumed: 'dateAssumed', unverified: 'dateUnverified' } as const;

export function DateInfo({ e, source }: { e: Election; source?: boolean }) {
  const { u, date, dateNote } = useI18n();
  return (
    <View>
      {e.election_date && <T style={{ fontWeight: '600' }}>{date(e.election_date, true)}</T>}
      <T small muted>{dateNote(e) ?? u(BASIS[e.date_basis])}</T>
      {source && <T small><A href={e.date_source}>{u('dateSource')}</A></T>}
    </View>
  );
}
