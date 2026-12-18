import { apiRequest, ROLE_KEY } from './client';
import { setItem } from '../state/stateStore';

function mockFetch(status: number, json: unknown) {
  const fn = vi.fn().mockResolvedValue({
    status,
    ok: status >= 200 && status < 300,
    json: () => (json === undefined ? Promise.reject(new Error('no json')) : Promise.resolve(json)),
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

describe('apiRequest', () => {
  it('unwraps the Ruuter response field on success', async () => {
    mockFetch(200, { response: { status: 'ok' } });
    expect(await apiRequest('GET', '/ping')).toEqual({ status: 200, ok: true, data: { status: 'ok' } });
  });

  it('returns the error body for a failing scenario', async () => {
    const fn = mockFetch(503, { response: { error: 'UNAVAILABLE' } });
    const result = await apiRequest('GET', '/ping', { query: { scenario: 'error' } });
    expect(result).toEqual({ status: 503, ok: false, data: { error: 'UNAVAILABLE' } });
    expect(fn.mock.calls[0][0]).toBe('/epr/v1/ping?scenario=error');
  });

  it('sends the stored role as x-role header', async () => {
    const fn = mockFetch(200, { response: {} });
    setItem(ROLE_KEY, 'registrar-chief');
    await apiRequest('GET', '/ping');
    expect(fn.mock.calls[0][1].headers['x-role']).toBe('registrar-chief');
  });

  it('prefers an explicit role and sends a JSON body', async () => {
    const fn = mockFetch(201, { response: { id: 'R-1' } });
    setItem(ROLE_KEY, 'producer');
    await apiRequest('POST', '/registrations', { role: 'community', body: { a: 1 } });
    const init = fn.mock.calls[0][1];
    expect(init.headers['x-role']).toBe('community');
    expect(init.headers['Content-Type']).toBe('application/json');
    expect(init.body).toBe('{"a":1}');
  });

  it('omits the role header when no role is set', async () => {
    const fn = mockFetch(200, { response: {} });
    await apiRequest('GET', '/ping');
    expect(fn.mock.calls[0][1].headers['x-role']).toBeUndefined();
  });

  it('returns null data when the body is not JSON', async () => {
    mockFetch(500, undefined);
    expect(await apiRequest('GET', '/ping')).toEqual({ status: 500, ok: false, data: null });
  });

  it('returns status 0 on a network failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
    expect(await apiRequest('GET', '/ping')).toEqual({ status: 0, ok: false, data: null });
  });
});
