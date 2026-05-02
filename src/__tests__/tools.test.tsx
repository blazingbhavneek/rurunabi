/**
 * Tests for src/copilot/tools.tsx — the code_executor action registration.
 *
 * useCopilotAction MUST be called with name="code_executor" exactly.
 * The AGUI protocol streams tool_calls by name — any mismatch and the
 * handler never fires.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render } from '@testing-library/react'
import React from 'react'

const { mockUseCopilotAction, mockRunAutomation } = vi.hoisted(() => ({
  mockUseCopilotAction: vi.fn(),
  mockRunAutomation: vi.fn(),
}))

vi.mock('@copilotkit/react-core', () => ({
  useCopilotAction: (config: unknown) => mockUseCopilotAction(config),
  CopilotKit: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}))

vi.mock('../bridge', () => ({ runAutomation: mockRunAutomation }))

import CodeExecutorTool from '../copilot/tools'

beforeEach(() => {
  mockUseCopilotAction.mockReset()
  mockRunAutomation.mockReset()
  mockRunAutomation.mockResolvedValue({ ok: true, result: ['r1'], error: null, executionTimeMs: 100 })
})

function registeredConfig() {
  return mockUseCopilotAction.mock.calls[0][0] as {
    name: string
    handler: (args: Record<string, unknown>) => unknown
  }
}

describe('CodeExecutorTool — useCopilotAction registration', () => {
  it('calls useCopilotAction on render', () => {
    render(<CodeExecutorTool />)
    expect(mockUseCopilotAction).toHaveBeenCalledTimes(1)
  })

  it('registers with name "code_executor" — exact string match', () => {
    render(<CodeExecutorTool />)
    expect(registeredConfig().name).toBe('code_executor')
  })

  it('does not register as "run_automation"', () => {
    render(<CodeExecutorTool />)
    expect(registeredConfig().name).not.toBe('run_automation')
  })

  it('does not register as "codeExecutor" (camelCase)', () => {
    render(<CodeExecutorTool />)
    expect(registeredConfig().name).not.toBe('codeExecutor')
  })

  it('does not register as "google_search"', () => {
    render(<CodeExecutorTool />)
    expect(registeredConfig().name).not.toBe('google_search')
  })
})

describe('CodeExecutorTool — handler calls runAutomation', () => {
  it('handler calls runAutomation', async () => {
    render(<CodeExecutorTool />)
    await registeredConfig().handler({ script: 'emit_result(1)', params: { query: 'x' } })
    expect(mockRunAutomation).toHaveBeenCalledTimes(1)
  })

  it('handler passes script to runAutomation', async () => {
    render(<CodeExecutorTool />)
    await registeredConfig().handler({ script: 'emit_result(99)', params: {} })
    expect(mockRunAutomation.mock.calls[0][0].script).toBe('emit_result(99)')
  })

  it('handler passes params to runAutomation', async () => {
    render(<CodeExecutorTool />)
    await registeredConfig().handler({ script: '', params: { query: 'tauri' } })
    expect(mockRunAutomation.mock.calls[0][0].params).toEqual({ query: 'tauri' })
  })

  it('handler always runs automation headful', async () => {
    render(<CodeExecutorTool />)
    await registeredConfig().handler({ script: '', params: {}, headless: true })
    expect(mockRunAutomation.mock.calls[0][0].headless).toBe(false)
  })

  it('handler returns something non-null for the LLM to process', async () => {
    render(<CodeExecutorTool />)
    const output = await registeredConfig().handler({ script: '', params: {} })
    expect(output).toBeDefined()
    expect(output).not.toBeNull()
  })
})
