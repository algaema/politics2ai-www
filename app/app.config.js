// Supported locales come from config/languages.json, so the app and the website always list the same languages.
const languages = require('../config/languages.json');
const locales = languages.map((l) => l.bcp47);

module.exports = {
  expo: {
    // The name under the icon on the home screen (iOS shows about 12 characters in full). The App Store name,
    // "Election Countdown for Australia", is set in App Store Connect.
    name: 'Election Countdown',
    slug: 'politics2ai',
    scheme: 'politics2ai',
    version: '1.0.0',
    orientation: 'default',
    icon: './assets/icon.png',
    userInterfaceStyle: 'automatic',
    plugins: [
      ['expo-router', { sitemap: false }],
      ['expo-localization', { supportsRTL: true, forcesRTL: false, supportedLocales: locales }],
      // Reminders are local notifications scheduled on the device: no push, so no APNs entitlement or server.
      ['expo-notifications', { enableRemoteNotifications: false }],
    ],
    ios: {
      supportsTablet: true,
      bundleIdentifier: 'site.politics2ai.app',
      // Set by the ios workflow for signed builds (a GitHub variable); EAS asks for it instead.
      ...(process.env.APPLE_TEAM_ID ? { appleTeamId: process.env.APPLE_TEAM_ID } : {}),
      // Only HTTPS through the system: no export-compliance paperwork for App Store Connect.
      config: { usesNonExemptEncryption: false },
    },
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
