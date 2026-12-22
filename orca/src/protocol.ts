export const origin = 'https://panel.invalid'
// Orca lets a panel wait at most 120 s for its worker, and the panel must outwait this.
export const actionTimeout = 100000
export type Request = { path: string; body?: string }
export type Result = { status: number; text: string }
export type Activation = { revision: string; repos: string[]; writes: string[] }
export type SetupStatus = { state: string; activation?: Activation | null }
export type Action =
  | { kind: 'desk' | 'setup' }
  | { kind: 'link'; url: string }
declare module 'orca' {
  interface PluginRequests {
    status: { input: null; output: SetupStatus }
    startAutomation: { input: { revision: string }; output: string }
    'dashboard.request': { input: Request; output: Result }
    open: { input: Action; output: string }
  }
}
