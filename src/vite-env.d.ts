/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_COPILOTKIT_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
