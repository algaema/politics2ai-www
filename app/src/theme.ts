import { Platform, useColorScheme } from 'react-native';

export const LIGHT = { bg: '#f6f5f1', fg: '#1d1d1b', mut: '#5d5d58', card: '#ffffff', line: '#dcdad2', link: '#1f5fb4', warn: '#e8731a', tile: '#1c1c1c' };
export const DARK: typeof LIGHT = { bg: '#161615', fg: '#ecebe6', mut: '#a5a39b', card: '#201f1e', line: '#37352f', link: '#8ab4f8', warn: '#e8731a', tile: '#3b3934' };

export const PARTY_COLOUR: Record<string, string> = { lab: '#d6322f', lib: '#1f5fb4', grn: '#1d9a4a', on: '#e8731a' };

const vars = (t: typeof LIGHT) => Object.entries(t).map(([k, v]) => `--${k}:${v}`).join(';');
/** On the web, colours are CSS variables, so static pages get dark mode with no JavaScript and no flash. */
export const THEME_CSS = `:root{color-scheme:light dark;${vars(LIGHT)}}@media(prefers-color-scheme:dark){:root{${vars(DARK)}}}html,body{margin:0;background:var(--bg)}a:focus-visible,button:focus-visible,[role=button]:focus-visible,select:focus-visible{outline:2px solid var(--link);outline-offset:2px}:target{outline:2px solid var(--link);outline-offset:4px}`;
const WEB_THEME = Object.fromEntries(Object.keys(LIGHT).map((k) => [k, `var(--${k})`])) as typeof LIGHT;

export function useTheme() {
  const dark = useColorScheme() === 'dark';
  return Platform.OS === 'web' ? WEB_THEME : dark ? DARK : LIGHT;
}
