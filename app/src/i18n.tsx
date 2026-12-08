import AsyncStorage from '@react-native-async-storage/async-storage';
import { getLocales } from 'expo-localization';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Platform } from 'react-native';
import { CONTENT, LANGUAGES, SITE, isTranslated } from '@/content';
import uiEn from '@/generated/ui.en.json';

export type UiKey = keyof typeof uiEn;
type Pack = { ui: Record<string, string>; elections: Record<string, { strings: Record<string, string>; bullets: Record<string, string> }> };
type State = { lang: string; pack: Pack | null; failed: boolean };

const WEB = Platform.OS === 'web';
const KEY = 'lang';
const EMPTY: State = { lang: 'en', pack: null, failed: false };
const known = (c?: string | null) => LANGUAGES.some((l) => l.code === c);

/** The hash can hold a language and a bullet anchor: #lang-fr, #nsw.energy.lab.1 or #lang-fr&nsw.energy.lab.1 */
export function readHash(): { lang?: string; anchor?: string } {
  const parts = decodeURIComponent(window.location.hash.slice(1)).split('&').filter(Boolean);
  const lang = parts.find((p) => p.startsWith('lang-'))?.slice(5);
  return { lang: known(lang) ? lang : undefined, anchor: parts.find((p) => !/^(lang|ai)-/.test(p)) };
}

/** Apps follow the system language; the switcher is web only. */
function systemLang(): string {
  for (const l of getLocales()) {
    if (l.languageCode === 'zh') {
      const hant = l.languageScriptCode === 'Hant' || ['TW', 'HK', 'MO'].includes(l.regionCode ?? '');
      return hant ? 'zh-hant' : 'zh-hans';
    }
    if (l.languageCode === 'fa' && l.regionCode === 'AF') return 'prs';
    const tag = l.languageTag.toLowerCase();
    const hit = LANGUAGES.find((x) => [x.code, x.bcp47.toLowerCase()].some((c) => c === tag || c === l.languageCode));
    if (hit) return hit.code;
  }
  return 'en';
}

async function fetchJson(path: string) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 10000);
  try {
    const res = await fetch(`${WEB ? '' : SITE.site_url}/api/v1/${path}`, { signal: ctrl.signal });
    if (!res.ok) throw new Error(`${path}: ${res.status}`);
    return await res.json();
  } finally {
    clearTimeout(timer);
  }
}

async function loadPack(lang: string): Promise<Pack> {
  const cacheKey = `pack:v1:${lang}`;
  try {
    const ids = Object.keys(CONTENT).filter((id) => isTranslated(id, lang));
    const [ui, ...els] = await Promise.all([
      fetchJson(`lang/${lang}/ui.json`),
      ...ids.map((id) => fetchJson(`lang/${lang}/${id}.json`)),
    ]);
    const pack: Pack = { ui, elections: Object.fromEntries(ids.map((id, i) => [id, els[i]])) };
    if (!WEB) AsyncStorage.setItem(cacheKey, JSON.stringify(pack)).catch(() => {});
    return pack;
  } catch (e) {
    const cached = WEB ? null : await AsyncStorage.getItem(cacheKey);
    if (cached) return JSON.parse(cached);
    throw e;
  }
}

const Ctx = createContext<State & { setLang: (l: string) => void }>({ ...EMPTY, setLang: () => {} });

export function I18nProvider({ children }: { children: ReactNode }) {
  // Always starts in English so the first client render matches the static HTML.
  const [wanted, setWanted] = useState('en');
  const [state, setState] = useState<State>(EMPTY);

  useEffect(() => {
    if (!WEB) {
      setWanted(systemLang());
      return;
    }
    const fromHash = () => {
      const { lang } = readHash();
      if (lang) setWanted(lang);
      return lang;
    };
    if (!fromHash()) {
      AsyncStorage.getItem(KEY).then((l) => known(l) && setWanted(l!), () => {});
    }
    window.addEventListener('hashchange', fromHash);
    return () => window.removeEventListener('hashchange', fromHash);
  }, []);

  useEffect(() => {
    let live = true;
    if (wanted === 'en') {
      setState(EMPTY);
      return;
    }
    loadPack(wanted).then(
      (pack) => live && setState({ lang: wanted, pack, failed: false }),
      () => live && setState({ ...EMPTY, failed: true })
    );
    return () => {
      live = false;
    };
  }, [wanted]);

  useEffect(() => {
    if (!WEB) return;
    const l = LANGUAGES.find((x) => x.code === state.lang)!;
    document.documentElement.lang = l.code === 'en' ? 'en-AU' : l.bcp47;
    document.documentElement.dir = l.rtl ? 'rtl' : 'ltr';
  }, [state.lang]);

  const setLang = useCallback((l: string) => {
    setState((s) => ({ ...s, failed: false }));
    setWanted(l);
    AsyncStorage.setItem(KEY, l).catch(() => {});
    window.history.replaceState(window.history.state, '', `#lang-${l}`);
  }, []);

  const value = useMemo(() => ({ ...state, setLang }), [state, setLang]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n(election?: string) {
  const { lang, pack, failed, setLang } = useContext(Ctx);
  return useMemo(() => {
    const rtl = LANGUAGES.find((l) => l.code === lang)!.rtl;
    const iso = (s: string) => isolate(s, rtl);
    const en = (election && CONTENT[election]?.strings) || {};
    const tr = election ? pack?.elections[election] : undefined;
    return {
      lang,
      rtl,
      failed,
      setLang,
      iso,
      u: (k: UiKey) => iso(pack?.ui[k] ?? uiEn[k]),
      /** Election-specific string, e.g. title or pn_lab */
      s: (k: string) => iso(tr?.strings[k] ?? en[k] ?? ''),
      bullet: (id: string, english: string) => iso(tr?.bullets[id] ?? english),
    };
  }, [lang, pack, failed, setLang, election]);
}

/** Wrap Latin and digit runs in Unicode isolates so names and amounts keep their own direction in RTL text. */
export function isolate(text: string, rtl: boolean): string {
  if (!rtl) return text;
  return text.replace(/\{\w+\}|[A-Za-z0-9$](?:[A-Za-z0-9$%.,'’:/\- ]*[A-Za-z0-9%])?/g, (m) =>
    m.startsWith('{') ? m : `⁨${m}⁩`
  );
}
