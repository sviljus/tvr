import type { ReactElement } from 'react';
import { CompanyScreen } from './screens/CompanyScreen';
import { HomeScreen } from './screens/HomeScreen';
import { ProfileScreen } from './screens/ProfileScreen';
import { QuestionnaireScreen } from './screens/QuestionnaireScreen';
import { RegisterScreen } from './screens/RegisterScreen';
import { ResultScreen } from './screens/ResultScreen';
import { TaraMockScreen } from './screens/TaraMockScreen';

// Marsruudid. Etapid 5-8 lisavad siia ridu; olemasolevaid ei muudeta.
export const ROUTES: { path: string; element: ReactElement }[] = [
  { path: '/', element: <HomeScreen /> },
  { path: '/tara-mock', element: <TaraMockScreen /> },
  { path: '/profile', element: <ProfileScreen /> },
  { path: '/company', element: <CompanyScreen /> },
  { path: '/questionnaire', element: <QuestionnaireScreen /> },
  { path: '/result', element: <ResultScreen /> },
  { path: '/register', element: <RegisterScreen /> },
];
