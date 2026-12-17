import { useLocalSearchParams } from 'expo-router';
import type { GenerateMetadataFunction } from 'expo-router/server';
import NotFound from '@/app/+not-found';
import { Comparison } from '@/components/Comparison';
import { Countdown } from '@/components/Countdown';
import { DateInfo } from '@/components/DateInfo';
import { Shell } from '@/components/Shell';
import { A, H, T } from '@/components/ui';
import { CONTENT, ELECTIONS, electionById } from '@/content';
import { useElections } from '@/live';
import { useI18n } from '@/i18n';
import { pageMetadata } from '@/metadata';

export function generateStaticParams() {
  return ELECTIONS.map((e) => ({ election: e.id }));
}

export const generateMetadata: GenerateMetadataFunction = (_request, params) => {
  const e = electionById(String(params.election));
  if (!e) return { title: 'Page not found', robots: { index: false } };
  const data = CONTENT[e.id];
  return pageMetadata(`/au/${e.id}`, data?.strings.title ?? `${e.title}: Party Policy Comparison`,
    `AI-generated, sourced comparison of party policies: ${e.name}. Informational and educational; not intended to influence how anyone votes.`, !!data);
};

export default function ElectionPage() {
  const { election } = useLocalSearchParams<{ election: string }>();
  const { u, s } = useI18n(election);
  // Live dates in the apps (the same as bundled on the web).
  const e = useElections().find((x) => x.id === election);
  if (!e) return <NotFound />;
  const data = CONTENT[e.id];
  return (
    <Shell title={data ? s('title') : `${e.title}: Party Policy Comparison`}>
      {data ? (
        <Comparison key={e.id} e={e} content={data.content} />
      ) : (
        <>
          <H level={1}>{e.title}</H>
          <DateInfo e={e} source />
          {e.polls_open && <Countdown target={e.polls_open} />}
          <T>{u('notPublished')}</T>
          <T>{u('commission')}: <A href={e.commission.url}>{e.commission.name}</A></T>
        </>
      )}
    </Shell>
  );
}
