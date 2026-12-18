import { useState } from 'react';
import { Button, Heading, Text } from '@tedi-design-system/react/tedi';
import { apiRequest } from './api/client';
import { resetAll } from './state/stateStore';

interface Ping {
  status?: string;
  error?: string;
}

// Etapi 1 skelett: näitab, et GUI räägib Ruuteriga (õnnestumine ja viga). Päris ekraanid tulevad etappidest 4+.
export default function App() {
  const [message, setMessage] = useState('Ühendust pole veel kontrollitud');

  async function ping(scenario?: string) {
    const result = await apiRequest<Ping>('GET', '/ping', scenario ? { query: { scenario } } : {});
    if (result.status === 0) setMessage('Ruuter ei vasta');
    else if (result.ok) setMessage(`Ruuter vastas: ${result.data?.status ?? 'ok'} (${result.status})`);
    else setMessage(`Viga ${result.status}: ${result.data?.error ?? 'teadmata'}`);
  }

  return (
    <main className="page">
      <Heading element="h1">Tootjavastutusregister (mock)</Heading>
      <Text>EPR I etapi mock-süsteem. See on prototüüp, mitte tootmislahendus.</Text>
      <div role="status">{message}</div>
      <Button onClick={() => void ping()}>Kontrolli ühendust</Button>
      <Button visualType="secondary" onClick={() => void ping('error')}>
        Simuleeri viga
      </Button>
      <Button
        visualType="neutral"
        onClick={() => {
          resetAll();
          setMessage('Demo olek lähtestatud');
        }}
      >
        Lähtesta demo
      </Button>
    </main>
  );
}
