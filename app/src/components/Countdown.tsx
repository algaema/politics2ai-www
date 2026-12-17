import { useEffect, useState } from 'react';
import { FlapCountdown, FlapDays } from '@/components/Flap';
import type { Election } from '@/types';

/** null until mounted, so static HTML never contains a stale time. */
export function useNow(every = 1000) {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    setNow(Date.now());
    const id = setInterval(() => setNow(Date.now()), every);
    return () => clearInterval(id);
  }, [every]);
  return now;
}

const POLLING_HOURS = 10; // 8am to 6pm
/** "Upcoming" only within 3 months (91 days, as in pipeline/plan.py) of polls opening. */
const UPCOMING_DAYS = 91;
/** Only for a confirmed or called date: an assumed or unset date gets no status. None before mount (now null),
 *  since the static HTML can't know how far away polling day is. */
export function statusOf(e: Election, now: number | null): 'upcoming' | 'in_progress' | 'concluded' | null {
  if (e.date_basis !== 'official' || !e.polls_open || now === null) return null;
  const open = Date.parse(e.polls_open);
  if (now < open) return open - now <= UPCOMING_DAYS * 86400e3 ? 'upcoming' : null;
  return now < open + POLLING_HOURS * 3600e3 ? 'in_progress' : 'concluded';
}

/** The split-flap board: days, then hours, minutes and seconds (compact: days only, for list cards). */
export function Countdown({ target, compact }: { target: string; compact?: boolean }) {
  const now = useNow();
  return compact ? <FlapDays target={target} now={now} /> : <FlapCountdown target={target} now={now} />;
}
