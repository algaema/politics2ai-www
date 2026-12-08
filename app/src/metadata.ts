import type { Metadata } from 'expo-router/server';
import { SITE } from '@/content';

export function pageMetadata(path: string, title: string, description: string, index = true): Metadata {
  const url = SITE.site_url + path;
  return {
    title,
    description,
    alternates: { canonical: url },
    robots: { index, follow: true },
    openGraph: { title, description, url, siteName: SITE.site_name, locale: 'en_AU', type: 'website' },
    twitter: { card: 'summary', title, description },
  };
}
