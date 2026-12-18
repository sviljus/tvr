import { useEffect, useState } from 'react';
import { Button, ChoiceGroup, Heading, Text, TextField } from '@tedi-design-system/react/tedi';
import { apiRequest } from '../api/client';
import { ErrorAlert } from '../components/ErrorAlert';
import { useNavigate } from 'react-router-dom';
import { saveOutcome } from '../state/session';

interface Question {
  id: string;
  text: string;
}
interface Tree {
  version?: string;
  questions?: Question[];
}
interface Answer {
  outcome?: string;
  error?: string;
}

const YES_NO = [
  { id: 'yes', value: 'yes', label: 'Jah' },
  { id: 'no', value: 'no', label: 'Ei' },
];

// 1.7-1.8 Akude otsustuspuu küsimustik (issue #3, #134).
export function QuestionnaireScreen() {
  const go = useNavigate();
  const [tree, setTree] = useState<Tree | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({ Q1: 'yes', Q2: 'no', Q3: 'yes' });
  const [supplier, setSupplier] = useState('');
  const [error, setError] = useState<{ code?: string; status: number } | null>(null);

  useEffect(() => {
    void apiRequest<Tree>('GET', '/questionnaires/battery').then((r) => setTree(r.data));
  }, []);

  async function submit() {
    const body = {
      placesOnMarket: answers.Q1 === 'yes',
      buysFromEstonianSupplier: answers.Q2 === 'yes',
      ownBrand: answers.Q3 === 'yes',
      supplierRegistryCode: supplier,
    };
    const result = await apiRequest<Answer>('POST', '/questionnaires/battery/answers', { body });
    if (result.ok && result.data?.outcome) {
      saveOutcome(result.data.outcome);
      go('/result');
    } else {
      setError({ code: result.data?.error, status: result.status });
    }
  }

  return (
    <>
      <Heading element="h2">Kohustuse küsimustik</Heading>
      {tree?.version && <Text>Otsustuspuu versioon {tree.version}</Text>}
      {error && <ErrorAlert {...error} />}
      {tree?.questions?.map((q) => (
        <ChoiceGroup
          key={q.id}
          id={q.id}
          name={q.id}
          label={q.text}
          inputType="radio"
          items={YES_NO.map((i) => ({ ...i, id: `${q.id}-${i.id}` }))}
          value={answers[q.id]}
          onChange={(v) => setAnswers({ ...answers, [q.id]: String(v) })}
        />
      ))}
      {answers.Q2 === 'yes' && (
        <TextField id="supplier" label="Eesti tarnija registrikood" value={supplier} onChange={setSupplier} />
      )}
      <Button onClick={() => void submit()}>Saada vastused</Button>
    </>
  );
}
