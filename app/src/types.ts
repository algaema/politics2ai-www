export type Source = { id: string; title: string; url: string; published: string | null; retrieved_at: string | null; archived_url: string | null };
export type Bullet = {
  id: string;
  topic: string;
  party: string | null;
  text: string;
  claim_type: 'party_claim' | 'fact' | 'poll' | 'not_found';
  source_ids: string[];
  retrieved_at: string | null;
  phase: 'before' | 'since';
  dated: string | null;
};
export type Content = {
  election: string;
  updated_at: string;
  provider: string;
  model: string | null;
  party_sources: Record<string, string[]>;
  date_sources: string[];
  context_sources: Record<string, string[]>;
  bullets: Bullet[];
  sources: Source[];
};
export type Election = {
  id: string;
  name: string;
  title: string;
  election_date: string | null;
  polls_open: string | null;
  term_start: string | null;
  date_basis: 'official' | 'statutory_assumed' | 'unverified';
  date_note: string | null;
  date_source: string;
  commission: { name: string; url: string };
  parties: string[];
  topics: string[];
  providers: Record<string, { updated_at: string; model: string | null }>;
};
export type Language = { code: string; label: string; bcp47: string; rtl: boolean };
