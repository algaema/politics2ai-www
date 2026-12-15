import contentJson from '@/generated/content.json';
import electionsJson from '@/generated/elections.json';
import languagesJson from '@/generated/languages.json';
import siteJson from '@/generated/site.json';
import translatedJson from '@/generated/translated.json';
import type { Content, Election, Language } from '@/types';

export const SITE = siteJson as {
  site_url: string;
  site_name: string;
  contact_email: string;
  authorisation: string;
  support_url: string;
  default_provider: string;
  providers: Record<string, string>;
};
export const ELECTIONS = electionsJson as unknown as Election[];
export const LANGUAGES = languagesJson as Language[];
export const CONTENT = contentJson as unknown as Record<string, { content: Content; strings: Record<string, string> } | undefined>;

export const isTranslated = (election: string, lang: string) =>
  lang === 'en' || !!(translatedJson as Record<string, string[] | undefined>)[election]?.includes(lang);

export const electionById = (id: string) => ELECTIONS.find((e) => e.id === id);
