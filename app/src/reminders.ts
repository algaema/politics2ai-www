import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useState } from 'react';
import { useI18n } from '@/i18n';
import { allow, schedule, SUPPORTED, type Reminder } from '@/notify';
import type { Election } from '@/types';

const KEY = 'reminders:v1';
const WEEK = 7 * 86400e3;

/** Reminders need a confirmed or called date: an assumed date can move. */
export const canRemind = (e: Election, now = Date.now()) =>
  SUPPORTED && e.date_basis === 'official' && !!e.polls_open && Date.parse(e.polls_open) > now;

/** One week before polls open, and when they open. */
export function remindersFor(e: Election, title: string, week: string, open: string): Reminder[] {
  const at = Date.parse(e.polls_open!);
  return [
    { id: `${e.id}:week`, at: at - WEEK, title, body: week },
    { id: `${e.id}:open`, at, title, body: open },
  ];
}

/** Which elections the reader asked to be reminded of, kept on the device; the schedule follows date and language changes. */
export function useReminders(elections: Election[]) {
  const { u, date, electionName, lang } = useI18n();
  const [on, setOn] = useState<string[] | null>(null);
  const [denied, setDenied] = useState(false);

  useEffect(() => {
    if (!SUPPORTED) return;
    AsyncStorage.getItem(KEY).then((v) => setOn(v ? JSON.parse(v) : []), () => setOn([]));
  }, []);

  const key = elections.map((e) => `${e.id}${e.polls_open}${e.date_basis}`).join();
  useEffect(() => {
    if (on === null) return;
    const list = elections
      .filter((e) => on.includes(e.id) && canRemind(e))
      .flatMap((e) =>
        remindersFor(e, electionName(e), u('notifyWeek').replace('{d}', date(e.election_date!, true)), u('notifyOpen'))
      );
    schedule(list).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [on, key, lang]);

  const toggle = useCallback(
    async (id: string) => {
      if (on === null) return;
      const next = on.includes(id) ? on.filter((x) => x !== id) : [...on, id];
      if (next.length > on.length && !(await allow())) {
        setDenied(true);
        return;
      }
      setDenied(false);
      setOn(next);
      AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {});
    },
    [on]
  );

  return { on: (id: string) => !!on?.includes(id), toggle, denied };
}
