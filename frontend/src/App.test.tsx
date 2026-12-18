import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App';
import { getItem, setItem } from './state/stateStore';

function stubFetch(status: number, json: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({ status, ok: status < 300, json: () => Promise.resolve(json) }),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('App', () => {
  it('shows the success answer from Ruuter', async () => {
    stubFetch(200, { response: { status: 'ok' } });
    render(<App />);
    await userEvent.click(screen.getByRole('button', { name: 'Kontrolli ühendust' }));
    expect(await screen.findByText('Ruuter vastas: ok (200)')).toBeInTheDocument();
  });

  it('shows the error scenario', async () => {
    stubFetch(503, { response: { error: 'UNAVAILABLE' } });
    render(<App />);
    await userEvent.click(screen.getByRole('button', { name: 'Simuleeri viga' }));
    expect(await screen.findByText('Viga 503: UNAVAILABLE')).toBeInTheDocument();
  });

  it('shows a message when Ruuter does not answer', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    render(<App />);
    await userEvent.click(screen.getByRole('button', { name: 'Kontrolli ühendust' }));
    expect(await screen.findByText('Ruuter ei vasta')).toBeInTheDocument();
  });

  it('falls back to defaults when the answer has no body', async () => {
    stubFetch(200, {});
    render(<App />);
    await userEvent.click(screen.getByRole('button', { name: 'Kontrolli ühendust' }));
    expect(await screen.findByText('Ruuter vastas: ok (200)')).toBeInTheDocument();
    stubFetch(500, {});
    await userEvent.click(screen.getByRole('button', { name: 'Simuleeri viga' }));
    expect(await screen.findByText('Viga 500: teadmata')).toBeInTheDocument();
  });

  it('resets the demo state', async () => {
    setItem('x', 1);
    render(<App />);
    await userEvent.click(screen.getByRole('button', { name: 'Lähtesta demo' }));
    expect(getItem('x', 0)).toBe(0);
    expect(screen.getByText('Demo olek lähtestatud')).toBeInTheDocument();
  });
});
