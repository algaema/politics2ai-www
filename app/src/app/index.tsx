import type { Metadata } from 'expo-router/server';
import { Home } from '@/components/Home';
import { pageMetadata } from '@/metadata';

export function generateMetadata(): Metadata {
  return pageMetadata('/', 'Next Election: When? Election Countdown for Australia',
    'Countdown to the next Australian federal, state and territory elections, with AI-generated, sourced comparisons of party policies.');
}

// The website's home page and the apps' first screen: the split-flap countdown.
export default Home;
