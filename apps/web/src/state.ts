export type Section = 'overview' | 'investigations' | 'repositories' | 'experiments' | 'evidence' | 'recovery' | 'settings'
export type Theme = 'light' | 'dark'

const supportedSections: readonly string[] = ['overview', 'investigations', 'repositories', 'experiments', 'evidence', 'recovery', 'settings']

export function parseSection(hash: string): Section {
  const candidate = hash.startsWith('#') ? hash.slice(1) : ''
  return supportedSections.includes(candidate) ? candidate as Section : 'overview'
}

export function parseTheme(value: string | null): Theme {
  return value === 'light' ? 'light' : 'dark'
}
