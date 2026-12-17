import { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Platform, StyleSheet, Text, View } from 'react-native';
import { useI18n } from '@/i18n';
import { useTheme } from '@/theme';

// A split-flap display, like an old airport departures board: each digit is a tile split across the middle, and when
// it changes the top half folds down over the old digit to show the new one.

const INK = '#f4f1e8';
const NATIVE = Platform.OS !== 'web';
type Size = { w: number; h: number; fs: number };
export const BIG: Size = { w: 52, h: 76, fs: 56 };
export const SMALL: Size = { w: 32, h: 46, fs: 32 };
export const MINI: Size = { w: 24, h: 34, fs: 22 };

function Half({ ch, top, z }: { ch: string; top: boolean; z: Size }) {
  const t = useTheme();
  return (
    <View style={[s.half, { backgroundColor: t.tile, height: z.h / 2, top: top ? 0 : z.h / 2 }, top ? s.topR : s.botR]}>
      <Text style={[s.digit, { top: top ? 0 : -z.h / 2, height: z.h, lineHeight: z.h, fontSize: z.fs }]}>{ch}</Text>
    </View>
  );
}

function Digit({ ch, z }: { ch: string; z: Size }) {
  const [now, setNow] = useState(ch);
  const [was, setWas] = useState(ch);
  const p = useRef(new Animated.Value(1)).current;
  useEffect(() => {
    if (ch === now) return;
    setWas(now);
    setNow(ch);
    p.setValue(0);
    Animated.timing(p, { toValue: 1, duration: 360, easing: Easing.inOut(Easing.quad), useNativeDriver: NATIVE }).start();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ch]);
  const fold = p.interpolate({ inputRange: [0, 0.5, 1], outputRange: ['0deg', '-90deg', '-90deg'] });
  const land = p.interpolate({ inputRange: [0, 0.5, 1], outputRange: ['90deg', '90deg', '0deg'] });
  return (
    <View style={{ width: z.w, height: z.h }}>
      <Half ch={now} top z={z} />
      <Half ch={was} top={false} z={z} />
      <Animated.View style={[StyleSheet.absoluteFill, { transformOrigin: 'center', transform: [{ perspective: 500 }, { rotateX: fold }] }]}>
        <Half ch={was} top z={z} />
      </Animated.View>
      <Animated.View style={[StyleSheet.absoluteFill, { transformOrigin: 'center', transform: [{ perspective: 500 }, { rotateX: land }] }]}>
        <Half ch={now} top={false} z={z} />
      </Animated.View>
      <View style={[s.split, { top: z.h / 2 - (z.h > 60 ? 1 : 0.5), height: z.h > 60 ? 2 : 1 }]} />
    </View>
  );
}

function Tiles({ text, z }: { text: string; z: Size }) {
  return (
    <View style={s.tiles}>
      {[...text].map((c, i) => (
        <Digit key={i} ch={c} z={z} />
      ))}
    </View>
  );
}

function split(target: string, now: number | null) {
  if (now === null) return null;
  const left = Math.max(0, Math.floor((Date.parse(target) - now) / 1000));
  return { d: Math.floor(left / 86400), h: Math.floor((left % 86400) / 3600), m: Math.floor((left % 3600) / 60), s: left % 60 };
}
const two = (n: number) => String(n).padStart(2, '0');

/** Days on the first line in large tiles; hours, minutes and seconds on the second in smaller ones. */
export function FlapCountdown({ target, now }: { target: string; now: number | null }) {
  const t = useTheme();
  const { u } = useI18n();
  const x = split(target, now);
  const days = x ? String(x.d).padStart(2, '0') : '––';
  const label = x ? `${x.d} ${u('ud')}, ${x.h} ${u('uh')}, ${x.m} ${u('um')}, ${x.s} ${u('us')}` : '';
  const group = (v: string, l: string) => (
    <View style={s.group}>
      <Tiles text={v} z={SMALL} />
      <Text style={[s.label, { color: t.mut }]}>{l}</Text>
    </View>
  );
  return (
    <View role="timer" aria-live="off" aria-label={label} accessible style={s.board}>
      <View style={s.group}>
        <Tiles text={days} z={BIG} />
        <Text style={[s.label, { color: t.mut }]}>{u('ud')}</Text>
      </View>
      <View style={s.line}>
        {group(x ? two(x.h) : '––', u('uh'))}
        <Text style={[s.colon, { color: t.mut }]}>:</Text>
        {group(x ? two(x.m) : '––', u('um'))}
        <Text style={[s.colon, { color: t.mut }]}>:</Text>
        {group(x ? two(x.s) : '––', u('us'))}
      </View>
    </View>
  );
}

/** Days only, in small tiles: for the cards in the two-column list. */
export function FlapDays({ target, now }: { target: string; now: number | null }) {
  const t = useTheme();
  const { u } = useI18n();
  const x = split(target, now);
  return (
    <View role="timer" aria-live="off" aria-label={x ? `${x.d} ${u('ud')}` : ''} accessible style={s.days}>
      <Tiles text={x ? String(x.d) : '–'} z={MINI} />
      <Text style={[s.label, { color: t.mut }]}>{u('ud')}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  board: { alignItems: 'center', gap: 10, marginVertical: 6 },
  line: { flexDirection: 'row', alignItems: 'flex-start', gap: 6 },
  group: { alignItems: 'center', gap: 3 },
  tiles: { flexDirection: 'row', gap: 3 },
  half: { position: 'absolute', left: 0, right: 0, overflow: 'hidden', backfaceVisibility: 'hidden' },
  topR: { borderTopLeftRadius: 6, borderTopRightRadius: 6 },
  botR: { borderBottomLeftRadius: 6, borderBottomRightRadius: 6 },
  digit: { position: 'absolute', left: 0, right: 0, textAlign: 'center', color: INK, fontWeight: '700', fontVariant: ['tabular-nums'] },
  split: { position: 'absolute', left: 0, right: 0, backgroundColor: 'rgba(0,0,0,0.55)' },
  label: { fontSize: 12 },
  colon: { fontSize: 26, fontWeight: '700', lineHeight: 46 },
  days: { flexDirection: 'row', alignItems: 'center', gap: 6, marginVertical: 4 },
});
