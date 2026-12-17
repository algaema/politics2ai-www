// Web: no reminders (the page has no notifications). The apps use notify.native.ts.
export type Reminder = { id: string; at: number; title: string; body: string };
export const SUPPORTED = false;
export async function allow(): Promise<boolean> {
  return false;
}
export async function schedule(_: Reminder[]): Promise<void> {}
