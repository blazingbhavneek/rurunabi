import { invoke } from '@tauri-apps/api/core'

export interface SetupStatus {
  uvAvailable: boolean
  browserPath: string | null
  browserReady?: boolean
  cacheDir: string
}

export interface AutomationResult {
  ok: boolean
  result: any
  error: string | null
  executionTimeMs: number
}

export interface AutomationPayload {
  script: string
  params: Record<string, any>
  headless: boolean
  browserPath?: string
}

export async function checkSetup(): Promise<SetupStatus> {
  return await invoke<SetupStatus>('check_setup')
}

export async function runAutomation(payload: AutomationPayload): Promise<AutomationResult> {
  return await invoke<AutomationResult>('run_automation', { payload })
}

export async function startSetup(): Promise<void> {
  return await invoke<void>('start_setup')
}
