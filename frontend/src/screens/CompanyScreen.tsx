import { useState } from 'react';
import { Button, Heading, Text, TextField } from '@tedi-design-system/react/tedi';
import { apiRequest } from '../api/client';
import { ErrorAlert } from '../components/ErrorAlert';
import { useNavigate } from 'react-router-dom';
import { saveCompany, type Company } from '../state/session';

interface Err {
  error?: string;
  existingRegistrationId?: string;
}

// 1.4-1.6 Ettevõtte valik, eeltäitmine, dubleeringu kontroll ja rolli taotlus (issue #4, #5, #25, #26).
export function CompanyScreen() {
  const go = useNavigate();
  const [code, setCode] = useState('');
  const [company, setCompany] = useState<Company | null>(null);
  const [error, setError] = useState<{ code?: string; status: number } | null>(null);
  const [existing, setExisting] = useState<string | null>(null);

  async function lookup() {
    setError(null);
    setExisting(null);
    setCompany(null);
    const result = await apiRequest<Company & Err>('GET', '/companies/lookup', { query: { registryCode: code } });
    if (result.ok && result.data) setCompany(result.data);
    else setError({ code: result.data?.error, status: result.status });
  }

  async function proceed() {
    if (!company) return;
    const dup = await apiRequest<Err>('POST', '/registrations/duplicate-check', {
      body: { registryCode: company.registryCode },
    });
    if (!dup.ok) {
      setExisting(dup.data?.existingRegistrationId ?? null);
      setError({ code: dup.data?.error, status: dup.status });
      return;
    }
    const req = await apiRequest<Err>('POST', '/me/role-requests', {
      body: { companyCode: company.registryCode, role: 'producer' },
    });
    if (!req.ok) {
      setError({ code: req.data?.error, status: req.status });
      return;
    }
    saveCompany(company);
    go('/questionnaire');
  }

  return (
    <>
      <Heading element="h2">Ettevõtte valik</Heading>
      <Text>Proovige koode 12345678 (vaba) või 87654321 (juba registreeritud).</Text>
      <TextField id="registry-code" label="Registrikood" value={code} onChange={setCode} />
      <Button onClick={() => void lookup()}>Otsi äriregistrist</Button>
      {error && <ErrorAlert {...error} />}
      {existing && <Text>Olemasolev registreering: {existing}</Text>}
      {company && (
        <>
          <Text>
            {company.name}, EMTAK {company.emtak}
          </Text>
          <Button onClick={() => void proceed()}>Jätka küsimustikuga</Button>
        </>
      )}
    </>
  );
}
