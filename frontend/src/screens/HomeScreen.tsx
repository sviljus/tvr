import { useState } from 'react';
import { Button, Heading, Text } from '@tedi-design-system/react/tedi';
import { apiRequest } from '../api/client';
import { ErrorAlert } from '../components/ErrorAlert';
import { useNavigate } from 'react-router-dom';

interface Login {
  redirectUrl?: string;
  error?: string;
}

// 1.1 Avaleht ja „Logi sisse" (issue #25).
export function HomeScreen() {
  const go = useNavigate();
  const [error, setError] = useState<{ code?: string; status: number } | null>(null);

  async function login(scenario?: string) {
    const result = await apiRequest<Login>('GET', '/auth/tara/login', scenario ? { query: { scenario } } : {});
    if (result.ok && result.data?.redirectUrl) go(result.data.redirectUrl);
    else setError({ code: result.data?.error, status: result.status });
  }

  return (
    <>
      <Heading element="h2">Tere tulemast</Heading>
      <Text>Akutootja kohustuse tuvastamine ja registreerimine. Logige sisse TARA kaudu (mock).</Text>
      {error && <ErrorAlert {...error} />}
      <Button onClick={() => void login()}>Logi sisse</Button>
      <Button visualType="secondary" onClick={() => void login('unavailable')}>
        Simuleeri TARA tõrget
      </Button>
    </>
  );
}
