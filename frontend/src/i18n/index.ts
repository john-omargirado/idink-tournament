const messages = {
  'app.title': 'IDink Tournament Manager',
  'nav.home': 'Home',
  'nav.about': 'About',
  'home.heading': 'Tournament manager',
  'home.placeholder': 'The tournament workspace is ready for setup.',
  'about.heading': 'About this app',
  'about.version': 'Version',
  'about.schemaVersion': 'Database schema',
  'about.changelog': 'Changelog',
  'about.loading': 'Loading app information...',
  'about.error': 'App information could not be loaded.',
} as const

export type TranslationKey = keyof typeof messages

export function t(key: TranslationKey): string {
  return messages[key]
}
