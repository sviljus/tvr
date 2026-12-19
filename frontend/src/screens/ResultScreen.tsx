import { useEffect, useState } from 'react';
import { Alert, Button, Heading, Text } from '@tedi-design-system/react/tedi';
import { apiRequest } from '../api/client';
import { ErrorAlert } from '../components/ErrorAlert';
import { useNavigate } from 'react-router-dom';
import { getOutcome } from '../state/session';

interface Result {
  obligation?: boolean;
  nextStep?: string;
  explanation?: string;
  error?: string;
}

// 1.10 Otsuse ekraan: kohustus on (suunab registreerimisele) või puudub (issue #3, #134).
export function ResultScreen() {
  const go = useNavigate();
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<{ code?: string; status: number } | null>(null);

  useEffect(() => {
    const outcome = getOutcome();
    void apiRequest<Result>('GET', '/questionnaires/battery/result', {
      query: outcome ? { outcome } : {},
    }).then((r) => {
      if (r.ok && r.data) setResult(r.data);
      else setError({ code: r.data?.error, status: r.status });
    });
  }, []);

  return (
    <>
      <Heading element="h2">Otsus</Heading>
      {error && <ErrorAlert {...error} />}
      {result && (
        <>
          <Alert type={result.obligation ? 'warning' : 'success'}>{result.explanation}</Alert>
          {result.obligation ? (
            <Button onClick={() => go('/register')}>Jätka registreerimisega</Button>
          ) : (
            <Text>Registreerimine ei ole vajalik.</Text>
          )}
        </>
      )}
    </>
  );
}
