import React from 'react';
import { useCopilotAction } from '@copilotkit/react-core';
import { runAutomation } from '../bridge';

const CodeExecutorTool: React.FC = () => {
  useCopilotAction({
    name: 'code_executor',
    description: 'Executes a Python Playwright script locally.',
    parameters: [
      {
        name: 'script',
        type: 'string',
        description: 'The Playwright script to execute.',
        required: true,
      },
      {
        name: 'params',
        type: 'object',
        description: 'The parameters to pass to the script.',
        required: true,
      },
    ],
    handler: async ({ script, params }) => {
      return await runAutomation({
        script: script as string,
        params: params as Record<string, any>,
        headless: false,
      });
    },
  });

  return null;
};

export default CodeExecutorTool;
