import { useEffect, useMemo, useState } from 'react';
import { Platform, Pressable, Share, StyleSheet, Text, View } from 'react-native';
import { Countdown, useNow } from '@/components/Countdown';
import { formatDate } from '@/components/DateInfo';
import { A, H, Note, T } from '@/components/ui';
import { SITE, isTranslated } from '@/content';
import { readHash, useI18n, type UiKey } from '@/i18n';
import { PARTY_COLOUR, useTheme } from '@/theme';
import type { Bullet, Content, Election } from '@/types';

const WEB = Platform.OS === 'web';

export function Comparison({ e, content }: { e: Election; content: Content }) {
  const t = useTheme();
  const { u, s: str, lang } = useI18n(e.id);
  const [topic, setTopic] = useState('all');
  // The reader may reorder the parties; the default is the configured order. Kept for this page view only.
  const [order, setOrder] = useState(e.parties);
  const refNo = useMemo(() => new Map(content.sources.map((x, i) => [x.id, i + 1])), [content]);

  // #lang-fr&<bullet> links: the browser cannot resolve these itself, so scroll once the language is in place.
  useEffect(() => {
    if (!WEB) return;
    const { anchor, lang: wanted } = readHash();
    if (anchor && (!wanted || wanted === lang)) document.getElementById(anchor)?.scrollIntoView();
  }, [lang]);

  const refs = (ids: string[]) =>
    ids.map((id) => {
      const n = refNo.get(id)!;
      const src = content.sources[n - 1];
      return (
        <Text key={id}>
          {' '}
          <A href={WEB ? `#ref${n}` : src.url} label={`[${n}] ${src.title}`} style={st.ref}>{`[${n}]`}</A>
        </Text>
      );
    });

  const context = str('ctx').split(/(\{\d\})/).map((part, i) => {
    const m = /^\{(\d)\}$/.exec(part);
    return <Text key={i}>{m ? refs(content.context_sources[m[1]] ?? []) : part}</Text>;
  });

  const card = (p: string | null) => [st.card, { backgroundColor: t.card, borderColor: t.line, borderTopColor: p ? PARTY_COLOUR[p] : t.mut }];

  return (
    <>
      {!isTranslated(e.id, lang) && <Note colour={t.warn}><T>{u('partial')}</T></Note>}
      <H level={1}>{str('title')}</H>
      <T muted>{str('sub')}</T>
      {!!str('notice') && <Note colour={t.warn}><T>{str('notice')}</T></Note>}
      <T small muted>
        {u('aiView')}: {SITE.providers[content.provider]} ({content.model ?? u('modelUnknown')}) · {u('updated')}: {formatDate(content.updated_at)}
      </T>

      <View style={[st.panel, { backgroundColor: t.card, borderColor: t.line }]}>
        <T style={{ fontWeight: '700' }}>{str('cdLabel')}{refs(content.date_sources)}</T>
        {e.polls_open && <Countdown target={e.polls_open} />}
        <Term e={e} />
      </View>

      <Note colour={t.link}>
        <T><Text style={{ fontWeight: '700' }}>{u('noteH')}</Text> {str('noteB')}</T>
      </Note>

      <PartyOrder e={e} order={order} setOrder={setOrder} />

      <View style={st.grid}>
        {order.map((p) => (
          <View key={p} style={card(p)}>
            <H level={2} style={st.cardTitle}>{str(`pn_${p}`)}</H>
            <T small muted>{str(`pd_${p}`)}{refs(content.party_sources[p] ?? [])}</T>
          </View>
        ))}
      </View>

      <View style={st.chips} role="group">
        {['all', ...e.topics].map((id) => {
          const on = topic === id;
          return (
            <Pressable key={id} role="button" aria-pressed={on} accessibilityState={{ selected: on }} onPress={() => setTopic(id)}
              style={[st.chip, { borderColor: t.line, backgroundColor: on ? t.fg : t.card }]}>
              <Text style={{ fontSize: 14, color: on ? t.bg : t.fg }}>{u(id === 'all' ? 'chipAll' : (`t_${id}` as UiKey))}</Text>
            </Pressable>
          );
        })}
      </View>

      {e.topics.filter((id) => topic === 'all' || topic === id).map((id) => {
        const inTopic = content.bullets.filter((b) => b.topic === id);
        const columns: (string | null)[] = id === 'polls' ? [null] : order;
        return (
          <View key={id} role="region" aria-label={u(`t_${id}` as UiKey)}>
            <H level={2}>{u(`t_${id}` as UiKey)}</H>
            <View style={st.grid}>
              {columns.map((p) => (
                <View key={p ?? 'all'} style={card(p)}>
                  {p && <H level={3}>{str(`pn_${p}`)}</H>}
                  <View role="list">
                    {inTopic.filter((b) => b.party === p).map((b) => (
                      <Item key={b.id} b={b} e={e} refs={refs(b.source_ids)} />
                    ))}
                  </View>
                </View>
              ))}
            </View>
          </View>
        );
      })}

      <H level={2}>{u('ctxH')}</H>
      <T small muted>{context}</T>

      <H level={2}>{u('refsH')}</H>
      <T small muted>{u('refsNote')}</T>
      <View role="list" {...(WEB ? ({ dir: 'ltr', lang: 'en' } as object) : {})}>
        {content.sources.map((x, i) => (
          <View key={x.id} role="listitem" id={`ref${i + 1}`} style={st.source}>
            <T small>{i + 1}. <A href={x.url}>{x.title}</A></T>
          </View>
        ))}
      </View>
    </>
  );
}

function PartyOrder({ e, order, setOrder }: { e: Election; order: string[]; setOrder: (o: string[]) => void }) {
  const t = useTheme();
  const { u, s: str, rtl } = useI18n(e.id);
  const [back, fwd] = rtl ? ['\u2192', '\u2190'] : ['\u2190', '\u2192']; // arrows follow the reading direction
  const move = (i: number, by: number) => {
    const j = i + by;
    if (j < 0 || j >= order.length) return;
    const next = [...order];
    [next[i], next[j]] = [next[j], next[i]];
    setOrder(next);
  };
  const shuffle = () => {
    let next = order;
    while (order.length > 1 && next.join() === order.join()) {
      next = [...order];
      for (let i = next.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [next[i], next[j]] = [next[j], next[i]];
      }
    }
    setOrder(next);
  };
  const isDefault = order.join() === e.parties.join();
  const btn = (label: string, onPress: () => void, text: string, disabled = false) => (
    <Pressable role="button" aria-label={label} aria-disabled={disabled} disabled={disabled} onPress={onPress}
      style={[st.chip, { borderColor: t.line, backgroundColor: t.card, opacity: disabled ? 0.4 : 1 }]}>
      <Text style={{ fontSize: 14, color: t.fg }}>{text}</Text>
    </Pressable>
  );
  return (
    <View role="group" aria-label={u('orderLabel')} style={[st.panel, { backgroundColor: t.card, borderColor: t.line }]}>
      <T small muted>{u('orderNote')}</T>
      <View style={st.chips}>
        {order.map((p, i) => {
          const name = str(`pn_${p}`);
          return (
            <View key={p} style={[st.orderItem, { borderColor: PARTY_COLOUR[p] }]}>
              {btn(u('moveEarlier').replace('{p}', name), () => move(i, -1), back, i === 0)}
              <Text style={{ fontSize: 14, color: t.fg, paddingHorizontal: 6, flexShrink: 1 }}>{name}</Text>
              {btn(u('moveLater').replace('{p}', name), () => move(i, 1), fwd, i === order.length - 1)}
            </View>
          );
        })}
      </View>
      <View style={st.chips}>
        {btn(u('shuffle'), shuffle, u('shuffle'))}
        {btn(u('orderDefault'), () => setOrder(e.parties), u('orderDefault'), isDefault)}
      </View>
    </View>
  );
}

function Term({ e }: { e: Election }) {
  const t = useTheme();
  const { s: str } = useI18n(e.id);
  const now = useNow(60000);
  if (!e.term_start || !e.polls_open) return null;
  const start = Date.parse(e.term_start);
  const end = Date.parse(e.polls_open);
  const pct = now === null ? null : Math.max(0, Math.min(100, ((now - start) / (end - start)) * 100));
  return (
    <>
      <View style={[st.bar, { backgroundColor: t.line }]} aria-hidden>
        <View style={{ height: '100%', width: `${pct ?? 0}%`, backgroundColor: t.link }} />
      </View>
      <T small muted>{pct === null ? ' ' : pct >= 100 ? str('polled') : str('termLine').replace('{p}', pct.toFixed(1))}</T>
    </>
  );
}

function useCanHover() {
  const [hover, setHover] = useState(false); // false on the server-rendered page, so the line is there without JavaScript
  useEffect(() => {
    if (!WEB || !window.matchMedia) return;
    const q = window.matchMedia('(hover: hover) and (pointer: fine)');
    setHover(q.matches);
    const on = () => setHover(q.matches);
    q.addEventListener?.('change', on);
    return () => q.removeEventListener?.('change', on);
  }, []);
  return hover;
}

function Item({ b, e, refs }: { b: Bullet; e: Election; refs: React.ReactNode }) {
  const t = useTheme();
  const election = e.id;
  const { bullet, u, lang } = useI18n(election);
  const when = [
    e.term_start && u(b.phase).replace('{d}', formatDate(e.term_start)),
    b.dated ? u('dated').replace('{d}', formatDate(b.dated)) : b.retrieved_at && u('checked').replace('{d}', formatDate(b.retrieved_at)),
  ].filter(Boolean).join(' · ');
  // Where the reader can hover (a mouse), the date line is a tooltip on the bullet instead of a line under it. Touch
  // screens, the app and pages without JavaScript keep the line, so the dates are never out of reach.
  const hover = useCanHover();
  const tip = (el: unknown) => {
    if (WEB && el instanceof HTMLElement) {
      if (hover && when) el.setAttribute('title', when);
      else el.removeAttribute('title');
    }
  };
  const [copied, setCopied] = useState(false);
  const url = `${SITE.site_url}/au/${election}#${lang === 'en' ? '' : `lang-${lang}&`}${b.id}`;
  const share = async () => {
    if (!WEB) {
      await Share.share({ message: url }).catch(() => {});
      return;
    }
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.location.hash = new URL(url).hash; // no clipboard access: put the link in the address bar
    }
  };
  const mail = `mailto:${SITE.contact_email}?subject=${encodeURIComponent(`Inaccuracy report: au/${election}/${b.id}`)}&body=${encodeURIComponent(`${url}\n\n"${b.text}"\n\n`)}`;
  const missing = b.claim_type === 'not_found';
  return (
    <View role="listitem" id={b.id} style={st.item}>
      <View ref={tip}>
        <T muted={missing} style={missing && { fontStyle: 'italic' }}>• {bullet(b.id, b.text)}{refs}</T>
      </View>
      {!!when && !hover && <T small muted>{when}</T>}
      <View style={st.actions}>
        <Pressable role="button" onPress={share}>
          <Text style={[st.action, { color: t.mut }]}>{copied ? u('copied') : u(WEB ? 'share' : 'shareApp')}</Text>
        </Pressable>
        <A href={mail} style={[st.action, { color: t.mut }]}>{u('report')}</A>
      </View>
    </View>
  );
}

const st = StyleSheet.create({
  panel: { borderWidth: 1, borderRadius: 12, paddingVertical: 14, paddingHorizontal: 16, marginVertical: 12 },
  bar: { height: 10, borderRadius: 6, overflow: 'hidden', marginVertical: 6 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  card: { flexGrow: 1, flexShrink: 1, flexBasis: 240, minWidth: 0, borderWidth: 1, borderTopWidth: 5, borderRadius: 10, paddingVertical: 10, paddingHorizontal: 12 },
  cardTitle: { fontSize: 16, lineHeight: 24, marginTop: 0, marginBottom: 4 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 14 },
  chip: { borderWidth: 1, borderRadius: 20, paddingVertical: 7, paddingHorizontal: 12 },
  orderItem: { flexDirection: 'row', alignItems: 'center', borderWidth: 2, borderRadius: 24, padding: 2, maxWidth: '100%' },
  item: { marginVertical: 5 },
  actions: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 14 },
  action: { fontSize: 12, lineHeight: 24, textDecorationLine: 'underline' },
  ref: { fontSize: 12 },
  source: { marginVertical: 3 },
});
