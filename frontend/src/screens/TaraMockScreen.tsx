import { useState } from 'react';
import { Button, ChoiceGroup, Heading } from '@tedi-design-system/react/tedi';
import { apiRequest } from '../api/client';
import { ErrorAlert } from '../components/ErrorAlert';
import { useNavigate } from 'react-router-dom';
import { savePerson } from '../state/session';

interface Identity {
  personCode?: string;
  name?: string;
  error?: string;
}

const PEOPLE = [
  { id: 'p1', value: 'EE-DEMO-1', label: 'Mari Maasikas (väljamõeldud isik)' },
  { id: 'p2', value: 'EE-NOEIDAS', label: 'Isik ilma eIDAS tunnuseta (veastsenaarium)' },
];

// 1.2 TARA mocki identiteedivalik ja tagasipöördumine (issue #25, #23).
export function TaraMockScreen() {
  const go = useNavigate();
  const [selected, setSelected] = useState('EE-DEMO-1');
  const [error, setError] = useState<{ code?: string; status: number } | null>(null);

  async function submit(cancelled: boolean) {
    const body = cancelled ? { cancelled: true } : { personCode: selected };
    const result = await apiRequest<Identity>('POST', '/auth/tara/callback', { body });
    if (result.ok && result.data?.personCode) {
      savePerson({ personCode: result.data.personCode, name: result.data.name ?? '' });
      go('/profile');
    } else {
      setError({ code: result.data?.error, status: result.status });
    }
  }

  return (
    <>
      <Heading element="h2">TARA mock: valige isik</Heading>
      {error && <ErrorAlert {...error} />}
      <ChoiceGroup
        id="tara-person"
        name="tara-person"
        label="Isik"
        inputType="radio"
        items={PEOPLE}
        value={selected}
        onChange={(v) => setSelected(String(v))}
      />
      <Button onClick={() => void submit(false)}>Jätka</Button>
      <Button visualType="secondary" onClick={() => void submit(true)}>
        Tühista
      </Button>
    </>
  );
}
