import { useEffect, type ReactNode } from 'react';
import { Platform, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { A, Nav, Note, T } from '@/components/ui';
import { LANGUAGES, SITE } from '@/content';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme';

const WEB = Platform.OS === 'web';

function LanguageSwitcher() {
  const t = useTheme();
  const { lang, setLang, u } = useI18n();
  return (
    <View style={s.lang}>
      <label htmlFor="lang" style={{ color: t.mut, fontFamily: 'system-ui, sans-serif', fontSize: 14 }}>{u('langLabel')}</label>
      <select
        id="lang"
        value={lang}
        onChange={(e) => setLang(e.target.value)}
        style={{ font: '15px system-ui, sans-serif', padding: '6px 10px', borderRadius: 8, border: `1px solid ${t.line}`, background: t.card, color: t.fg, maxWidth: '100%' }}
      >
        {LANGUAGES.map((l) => (
          <option key={l.code} value={l.code}>{l.label}</option>
        ))}
      </select>
    </View>
  );
}

/** Shared by every page: statements, language switcher (web only) and footer. */
export function Shell({ title, children, home, notesLast }: { title: string; children: ReactNode; home?: boolean; notesLast?: boolean }) {
  const t = useTheme();
  const { u, lang, rtl, failed } = useI18n();
  // The static HTML has the English title; this follows language changes and in-page navigation.
  useEffect(() => {
    if (WEB) document.title = title.replace(/[\u2068\u2069]/g, '');
  }, [title]);
  // The translation note and the statements: at the top of every page, or after the content (the apps' countdown screen).
  const statements = (
    <>
      {lang !== 'en' && <Note colour={t.warn}><T>{u('trNote')}</T></Note>}
      <Note colour={t.warn}>
        <T>{u('aiNotice')}</T>
        <T>{u('sourceGap')}</T>
        <T>{u('digital')}</T>
        <T>{u('purpose')}</T>
      </Note>
    </>
  );
  const body = (
    <View style={s.page} {...(WEB ? ({ dir: rtl ? 'rtl' : 'ltr' } as object) : {})}>
      <View role="banner">
        <View style={s.top}>
          {home ? <View /> : <Nav href={WEB ? '/au' : '/'}>{u('allElections')}</Nav>}
          {WEB && <LanguageSwitcher />}
        </View>
        {failed && <Note colour={t.warn}><T>{u('trFailed')}</T></Note>}
        {!notesLast && statements}
      </View>
      <View role="main">{children}</View>
      {notesLast && <View style={s.last}>{statements}</View>}
      <View role="contentinfo" style={[s.footer, { borderColor: t.line }]}>
        <T small muted>
          {SITE.site_name} · {u('contact')}: <A href={`mailto:${SITE.contact_email}`}>{SITE.contact_email}</A>
        </T>
      </View>
    </View>
  );
  // The web page scrolls the document itself, so #anchors and browser find work as usual.
  if (WEB) return body;
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: t.bg }}>
      <ScrollView>{body}</ScrollView>
    </SafeAreaView>
  );
}

const s = StyleSheet.create({
  page: { width: '100%', maxWidth: 1180, alignSelf: 'center', padding: 16 },
  top: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 8 },
  lang: { flexDirection: 'row', alignItems: 'center', gap: 8, maxWidth: '100%' },
  footer: { borderTopWidth: 1, marginTop: 28, paddingTop: 12 },
  last: { marginTop: 24 },
});
