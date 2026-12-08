// Supported locales come from config/languages.json, so the app and the website always list the same languages.
const languages = require('../config/languages.json');
const locales = languages.map((l) => l.bcp47);

module.exports = {
  expo: {
    name: 'Politics2AI',
    slug: 'politics2ai',
    scheme: 'politics2ai',
    version: '0.1.0',
    orientation: 'default',
    icon: './assets/icon.png',
    userInterfaceStyle: 'automatic',
    plugins: [
      ['expo-router', { sitemap: false }],
      ['expo-localization', { supportsRTL: true, forcesRTL: false, supportedLocales: locales }],
    ],
    ios: { supportsTablet: true, bundleIdentifier: 'site.politics2ai.app' },
    android: {
      package: 'site.politics2ai.app',
      adaptiveIcon: {
        backgroundColor: '#E6F4FE',
        foregroundImage: './assets/android-icon-foreground.png',
        backgroundImage: './assets/android-icon-background.png',
        monochromeImage: './assets/android-icon-monochrome.png',
      },
    },
    web: { bundler: 'metro', output: 'static', favicon: './assets/favicon.png' },
  },
};
