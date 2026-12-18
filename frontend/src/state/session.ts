import { getItem, removeItem, setItem } from './stateStore';

// Ühised sessiooni võtmed ja tüübid. Etapid 5-8 lisavad siia oma võtmeid, olemasolevaid ei muudeta.
export const KEYS = {
  person: 'person',
  company: 'company',
  outcome: 'outcome',
} as const;

export interface Person {
  personCode: string;
  name: string;
}

export interface Company {
  registryCode: string;
  name: string;
  emtak: string;
}

export const getPerson = () => getItem<Person | null>(KEYS.person, null);
export const getCompany = () => getItem<Company | null>(KEYS.company, null);
export const getOutcome = () => getItem<string | null>(KEYS.outcome, null);
// Sisselogimine fikseerib demo rolli (vaikimisi tootja), et päringud saadaksid alati päise x-role.
export function savePerson(person: Person): void {
  setItem(KEYS.person, person);
  setItem('role', getItem<string>('role', 'producer'));
}
export const saveCompany = (company: Company) => setItem(KEYS.company, company);
export const saveOutcome = (outcome: string) => setItem(KEYS.outcome, outcome);

export function logout(): void {
  removeItem(KEYS.person);
  removeItem(KEYS.company);
  removeItem(KEYS.outcome);
  removeItem('role');
}
