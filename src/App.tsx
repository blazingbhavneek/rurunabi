import React, { useEffect, useState } from 'react';
import { CopilotKit } from '@copilotkit/react-core';
import { CopilotChat } from '@copilotkit/react-ui';
import CodeExecutorTool from './copilot/tools';
import SetupWizard from './components/SetupWizard';
import { checkSetup, SetupStatus } from './bridge';
import { COPILOTKIT_RUNTIME_URL } from './copilot/config';

const App: React.FC = () => {
  const [setupStatus, setSetupStatus] = useState<SetupStatus | null>(null);

  useEffect(() => {
    checkSetup().then(setSetupStatus).catch(console.error);
  }, []);

  const hasBrowser = setupStatus?.browserReady ?? Boolean(setupStatus?.browserPath);
  const needsSetup = setupStatus && (!setupStatus.uvAvailable || !hasBrowser);

  return (
    <CopilotKit runtimeUrl={COPILOTKIT_RUNTIME_URL} useSingleEndpoint={true}>
      <div className="app-container">
        {!setupStatus ? (
          <div className="loading">Initializing Rurunabi...</div>
        ) : needsSetup ? (
          <SetupWizard onComplete={() => checkSetup().then(setSetupStatus)} />
        ) : (
          <div className="chat-container">
            <CodeExecutorTool />
            <CopilotChat
              instructions="You are a browser automation assistant."
              className="copilot-chat"
            />
          </div>
        )}
      </div>
    </CopilotKit>
  );
};

export default App;
