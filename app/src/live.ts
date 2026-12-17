import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';
import { AppState, Platform } from 'react-native';
import { ELECTIONS } from '@/content';
import { fetchJson } from '@/i18n';
import type { Election } from '@/types';

const KEY = 'manifest:v1';
const EVERY = 3600e3; // refetch when the app comes back to the foreground, at most hourly
const BASES = ['official', 'statutory_assumed', 'unverified'];
const iso = (v: unknown) => v === null || (typeof v === 'string' && !Number.isNaN(Date.parse(v)));

/** The fields an app takes from the live manifest: an election can be called, or its date move, between app releases.
 *  Everything else (names, parties, comparisons) stays as bundled. */
type Dates = Pick<Election, 'election_date' | 'polls_open' | 'date_basis' | 'date_note' | 'date_source'>;

export function datesFrom(manifest: unknown): Record<string, Dates> {
  const out: Record<string, Dates> = {};
  const list = (manifest as { version?: number; elections?: unknown[] } | null)?.elections;
  if ((manifest as { version?: number } | null)?.version !== 1 || !Array.isArray(list)) return out;
  for (const x of list as Record<string, unknown>[]) {
    if (typeof x?.id !== 'string' || !BASES.includes(x.date_basis as string)) continue;
    if (!iso(x.election_date) || !iso(x.polls_open)) continue;
    if (!(x.date_note === null || typeof x.date_note === 'string') || typeof x.date_source !== 'string') continue;
    out[x.id] = {
      election_date: x.election_date as string | null,
      polls_open: x.polls_open as string | null,
      date_basis: x.date_basis as Election['date_basis'],
      date_note: x.date_note as string | null,
      date_source: x.date_source,
    };
  }
  return out;
}

export const withDates = (base: Election[], dates: Record<string, Dates>) => base.map((e) => (dates[e.id] ? { ...e, ...dates[e.id] } : e));

/** Elections with the latest dates: bundled on the web (the page is rebuilt when they change); in the apps, the last
 *  manifest fetched from the site, cached for offline use. */
export function useElections(): Election[] {
  const [dates, setDates] = useState<Record<string, Dates>>({});
  useEffect(() => {
    if (Platform.OS === 'web') return;
    let live = true;
    let last = 0;
    const refresh = () => {
      if (Date.now() - last < EVERY) return;
      last = Date.now();
      fetchJson('manifest.json').then(
        (m) => {
          const d = datesFrom(m);
          if (!live || !Object.keys(d).length) return;
          setDates(d);
          AsyncStorage.setItem(KEY, JSON.stringify(m)).catch(() => {});
        },
        () => {
          last = 0; // offline: try again next time
        }
      );
    };
    AsyncStorage.getItem(KEY).then((c) => live && c && setDates((d) => (Object.keys(d).length ? d : datesFrom(JSON.parse(c)))), () => {});
    refresh();
    const sub = AppState.addEventListener('change', (s) => s === 'active' && refresh());
    return () => {
      live = false;
      sub.remove();
    };
  }, []);
  return withDates(ELECTIONS, dates);
}
