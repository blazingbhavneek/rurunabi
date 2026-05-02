/**
 * Tests for bridge.ts — the Tauri IPC layer.
 *
 * Verifies exact invoke() call signatures. If command names or field names
 * are wrong, Rust will reject the call silently or return an error.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

const { mockInvoke } = vi.hoisted(() => ({
  mockInvoke: vi.fn()
}))

vi.mock('@tauri-apps/api/core', () => ({ invoke: mockInvoke }))

// Force Tauri env so bridge doesn't fall through to browser simulation
Object.defineProperty(window, '__TAURI_INTERNALS__', {
  value: {},
  writable: true,
})

import { checkSetup, runAutomation } from '../bridge'

beforeEach(() => {
  mockInvoke.mockReset()
  mockInvoke.mockResolvedValue({})
})

describe('checkSetup', () => {
  it('invokes "check_setup" (snake_case, matching Rust command name)', async () => {
    mockInvoke.mockResolvedValue({ uvAvailable: true, browserPath: null, cacheDir: '' })
    await checkSetup()
    expect(mockInvoke).toHaveBeenCalledWith('check_setup')
  })

  it('passes no payload — check_setup takes zero arguments', async () => {
    mockInvoke.mockResolvedValue({ uvAvailable: false, browserPath: null, cacheDir: '' })
    await checkSetup()
    // invoke called with exactly one arg (the command name)
    expect(mockInvoke.mock.calls[0]).toHaveLength(1)
  })

  it('returns the SetupStatus from invoke', async () => {
    const status = { uvAvailable: true, browserPath: '/usr/bin/chrome', cacheDir: '/tmp' }
    mockInvoke.mockResolvedValue(status)
    const result = await checkSetup()
    expect(result).toEqual(status)
  })
})

describe('runAutomation', () => {
  const basePayload = { script: 'emit_result(1)', params: { query: 'cats' }, headless: true }

  it('invokes "run_automation" (snake_case, matching Rust command name)', async () => {
    mockInvoke.mockResolvedValue({ ok: true, result: [], error: null, executionTimeMs: 0 })
    await runAutomation(basePayload)
    expect(mockInvoke).toHaveBeenCalledWith('run_automation', expect.any(Object))
  })

  it('passes script in payload', async () => {
    mockInvoke.mockResolvedValue({ ok: true, result: null, error: null, executionTimeMs: 0 })
    await runAutomation({ ...basePayload, script: 'emit_result(42)' })
    expect(mockInvoke.mock.calls[0][1].payload.script).toBe('emit_result(42)')
  })

  it('passes params in payload', async () => {
    mockInvoke.mockResolvedValue({ ok: true, result: null, error: null, executionTimeMs: 0 })
    await runAutomation({ ...basePayload, params: { query: 'tauri' } })
    expect(mockInvoke.mock.calls[0][1].payload.params).toEqual({ query: 'tauri' })
  })

  it('passes headless flag in payload', async () => {
    mockInvoke.mockResolvedValue({ ok: true, result: null, error: null, executionTimeMs: 0 })
    await runAutomation({ ...basePayload, headless: false })
    expect(mockInvoke.mock.calls[0][1].payload.headless).toBe(false)
  })

  it('sends browserPath as camelCase — Rust serde rename_all = "camelCase"', async () => {
    mockInvoke.mockResolvedValue({ ok: true, result: null, error: null, executionTimeMs: 0 })
    await runAutomation({ ...basePayload, browserPath: '/usr/bin/chrome' })
    const payload = mockInvoke.mock.calls[0][1].payload
    expect(payload.browserPath).toBe('/usr/bin/chrome')
    expect(payload.browser_path).toBeUndefined()
  })

  it('omits browserPath when not provided', async () => {
    mockInvoke.mockResolvedValue({ ok: true, result: null, error: null, executionTimeMs: 0 })
    await runAutomation(basePayload)
    const payload = mockInvoke.mock.calls[0][1].payload
    expect(payload.browserPath).toBeUndefined()
  })

  it('returns the AutomationResult from invoke', async () => {
    const mockResult = { ok: true, result: ['title1', 'title2'], error: null, executionTimeMs: 500 }
    mockInvoke.mockResolvedValue(mockResult)
    const result = await runAutomation(basePayload)
    expect(result).toEqual(mockResult)
  })
})
