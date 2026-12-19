import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import type { ReactElement } from 'react';
import App from './App';

export function stubFetch(responses: Array<{ status: number; json: unknown } | 'offline'>) {
  const fn = vi.fn();
  for (const r of responses) {
    if (r === 'offline') fn.mockRejectedValueOnce(new Error('offline'));
    else fn.mockResolvedValueOnce({ status: r.status, ok: r.status < 300, json: () => Promise.resolve(r.json) });
  }
  vi.stubGlobal('fetch', fn);
  return fn;
}

export function renderApp(path = '/') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

export function renderAt(ui: ReactElement, path = '/') {
  return render(<MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>);
}
