import { Shell } from '@/components/Shell';
import { H, Nav } from '@/components/ui';
import { ELECTIONS } from '@/content';
import { useI18n } from '@/i18n';

export default function NotFound() {
  const { u } = useI18n();
  return (
    <Shell title={u('notFound')}>
      <H level={1}>{u('notFound')}</H>
      {ELECTIONS.map((e) => (
        <Nav key={e.id} href={`/au/${e.id}`}>{e.name}</Nav>
      ))}
    </Shell>
  );
}
