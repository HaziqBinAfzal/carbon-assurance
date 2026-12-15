import React from 'react';
import { createRoot } from 'react-dom/client';
import AuditorWorkspace from './AuditorWorkspace';

createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
        <AuditorWorkspace />
    </React.StrictMode>
);
