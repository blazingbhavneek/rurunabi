/**
 * Tests for src/App.tsx
 *
 * App is the root — it must mount CopilotKit at the top level and
 * render the chat UI. Without CopilotKit at the root, useCopilotAction
 * in any child component will throw.
 */
import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import React from 'react'

vi.mock('@copilotkit/react-core', () => ({
  CopilotKit: ({
    children,
    runtimeUrl,
    useSingleEndpoint,
  }: {
    children: React.ReactNode
    runtimeUrl: string
    useSingleEndpoint?: boolean
  }) => (
    <div
      data-testid="copilot-kit-root"
      data-runtime-url={runtimeUrl}
      data-single-endpoint={String(useSingleEndpoint)}
    >
      {children}
    </div>
  ),
  useCopilotAction: vi.fn(),
}))

vi.mock('@copilotkit/react-ui', () => ({
  CopilotChat: () => <div data-testid="copilot-chat" />,
  CopilotPopup: () => <div data-testid="copilot-popup" />,
}))

vi.mock('../bridge', () => ({
  checkSetup: vi.fn().mockResolvedValue({
    uvAvailable: true,
    browserPath: null,
    browserReady: true,
    cacheDir: '',
  }),
  runAutomation: vi.fn(),
}))

import App from '../App'

describe('App component', () => {
  it('renders without crashing', async () => {
    render(<App />)
    expect(await screen.findByTestId('copilot-chat')).toBeDefined()
  })

  it('has CopilotKit provider at root level', async () => {
    render(<App />)
    await screen.findByTestId('copilot-chat')
    expect(screen.getByTestId('copilot-kit-root')).toBeDefined()
  })

  it('CopilotKit runtimeUrl ends with "/copilotkit"', async () => {
    render(<App />)
    await screen.findByTestId('copilot-chat')
    const url = screen.getByTestId('copilot-kit-root').getAttribute('data-runtime-url')
    expect(url).toContain('/copilotkit')
  })

  it('uses CopilotKit single-endpoint transport', async () => {
    render(<App />)
    await screen.findByTestId('copilot-chat')
    expect(screen.getByTestId('copilot-kit-root').getAttribute('data-single-endpoint')).toBe('true')
  })

  it('renders the CopilotKit chat UI', async () => {
    render(<App />)
    expect(await screen.findByTestId('copilot-chat')).toBeDefined()
  })
})
