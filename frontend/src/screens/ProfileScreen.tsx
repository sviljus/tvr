import { useEffect, useState } from 'react';
import { Button, Heading, Text } from '@tedi-design-system/react/tedi';
import { apiRequest } from '../api/client';
import { ErrorAlert } from '../components/ErrorAlert';
import { useNavigate } from 'react-router-dom';

interface RoleEntry {
  role: string;
  companyCode: string;
  companyName: string;
}
interface Me {
  name?: string;
  roles?: RoleEntry[];
  error?: string;
}

// 1.3 Minu profiil ja rollid (issue #24, #26).
export function ProfileScreen() {
  const go = useNavigate();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<{ code?: string; status: number } | null>(null);

  useEffect(() => {
    void apiRequest<Me>('GET', '/me').then((result) => {
      if (result.ok && result.data) setMe(result.data);
      else setError({ code: result.data?.error, status: result.status });
    });
  }, []);

  return (
    <>
      <Heading element="h2">Minu profiil</Heading>
      {error && <ErrorAlert {...error} />}
      {me && (
        <>
          <Text>Sisse logitud: {me.name}</Text>
          <ul>
            {me.roles?.map((r) => (
              <li key={`${r.role}-${r.companyCode}`}>
                {r.role} ({r.companyName}, {r.companyCode})
              </li>
            ))}
          </ul>
          <Button onClick={() => go('/company')}>Jätka ettevõtte valikuga</Button>
        </>
      )}
    </>
  );
}
