import React, { useState } from 'react';
import { startSetup } from '../bridge';

interface SetupWizardProps {
  onComplete: () => void;
}

const SetupWizard: React.FC<SetupWizardProps> = ({ onComplete }) => {
  const [installing, setInstalling] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleStartSetup = async () => {
    setInstalling(true);
    setError(null);
    try {
      await startSetup();
      onComplete();
    } catch (err) {
      console.error('Setup failed:', err);
      setError(String(err));
    } finally {
      setInstalling(false);
    }
  };

  return (
    <div className="setup-wizard">
      <h2>First-Run Setup</h2>
      <p>Rurunabi needs to set up its Python environment and browser automation tools.</p>
      
      {installing ? (
        <div className="installing">
          <p>Installing dependencies... please wait.</p>
          <div className="spinner"></div>
        </div>
      ) : (
        <>
          {error && <div className="error-message" style={{ color: '#f87171', marginBottom: '1rem' }}>{error}</div>}
          <button onClick={handleStartSetup}>
            Start Setup
          </button>
        </>
      )}
    </div>
  );
};

export default SetupWizard;
