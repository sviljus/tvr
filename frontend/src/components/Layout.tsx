import { useState, type ReactNode } from 'react';
import { Button, Heading } from '@tedi-design-system/react/tedi';
import { ROLES } from '../roles';
import { getItem, resetAll, setItem } from '../state/stateStore';
import { useNavigate } from 'react-router-dom';

// Ühine raam: pealkiri, demo-rollivalik (x-role) ja „Lähtesta demo". Etapid 5-8 kasutavad seda sellisena.
export function Layout({ children }: { children: ReactNode }) {
  const go = useNavigate();
  const [role, setRole] = useState(() => getItem<string>('role', 'producer'));
  return (
    <main className="page">
      <Heading element="h1">Tootjavastutusregister (mock)</Heading>
      <label>
        Demo roll (ei ole autoriseerimine){' '}
        <select
          aria-label="Demo roll"
          value={role}
          onChange={(e) => {
            setRole(e.target.value);
            setItem('role', e.target.value);
          }}
        >
          {ROLES.map((r) => (
            <option key={r.code} value={r.code}>
              {r.label}
            </option>
          ))}
        </select>
      </label>
      {children}
      <Button
        visualType="neutral"
        onClick={() => {
          resetAll();
          setRole('producer');
          go('/');
        }}
      >
        Lähtesta demo
      </Button>
    </main>
  );
}
