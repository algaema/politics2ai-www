import { Shell } from '@/components/Shell';
import { H, Nav } from '@/components/ui';
import { ELECTIONS } from '@/content';
import { useI18n } from '@/i18n';

export default function NotFound() {
  const { u, electionName } = useI18n();
  return (
    <Shell title={u('notFound')}>
      <H level={1}>{u('notFound')}</H>
      {ELECTIONS.map((e) => (
        <Nav key={e.id} href={`/au/${e.id}`}>{electionName(e)}</Nav>
      ))}
    </Shell>
  );
}
