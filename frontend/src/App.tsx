import { Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { ROUTES } from './routes';

export default function App() {
  return (
    <Layout>
      <Routes>
        {ROUTES.map(({ path, element }) => (
          <Route key={path} path={path} element={element} />
        ))}
        <Route path="*" element={ROUTES[0].element} />
      </Routes>
    </Layout>
  );
}
