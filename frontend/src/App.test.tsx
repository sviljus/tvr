import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { getItem } from './state/stateStore';
import { renderApp, stubFetch } from './testUtils';

beforeEach(() => sessionStorage.clear());
afterEach(() => vi.unstubAllGlobals());

const ok = (json: unknown, status = 200) => ({ status, json: { response: json } });
const tree = ok({ version: 'v1', questions: [{ id: 'Q1', text: 'K1' }, { id: 'Q2', text: 'K2' }, { id: 'Q3', text: 'K3' }] });

describe('J1 sisenemine', () => {
  it('viib kogu teekonna läbi: login, TARA, profiil, ettevõte, küsimustik, otsus', async () => {
    stubFetch([
      ok({ redirectUrl: '/tara-mock' }),
      ok({ personCode: 'EE-DEMO-1', name: 'Mari Maasikas' }),
      ok({ name: 'Mari Maasikas', roles: [{ role: 'producer', companyCode: '12345678', companyName: 'Näidis Akud OÜ' }] }),
      ok({ registryCode: '12345678', name: 'Näidis Akud OÜ', emtak: '27201' }),
      ok({ available: true }),
      ok({ requestId: 'RR-1', status: 'PENDING' }, 201),
      tree,
      ok({ outcome: 'PRODUCER' }),
      ok({ obligation: true, nextStep: 'REGISTER', explanation: 'Kohustus on' }),
    ]);
    renderApp();
    await userEvent.click(screen.getByRole('button', { name: 'Logi sisse' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Jätka' }));
    expect(await screen.findByText('Sisse logitud: Mari Maasikas')).toBeInTheDocument();
    expect(getItem('person', null)).toEqual({ personCode: 'EE-DEMO-1', name: 'Mari Maasikas' });
    expect(getItem('role', null)).toBe('producer');
    await userEvent.click(screen.getByRole('button', { name: 'Jätka ettevõtte valikuga' }));
    await userEvent.type(screen.getByLabelText('Registrikood'), '12345678');
    await userEvent.click(screen.getByRole('button', { name: 'Otsi äriregistrist' }));
    expect(await screen.findByText(/Näidis Akud OÜ, EMTAK 27201/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Jätka küsimustikuga' }));
    expect(await screen.findByText('Otsustuspuu versioon v1')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Saada vastused' }));
    expect(await screen.findByText('Kohustus on')).toBeInTheDocument();
    expect(getItem('outcome', null)).toBe('PRODUCER');
    await userEvent.click(screen.getByRole('button', { name: 'Jätka registreerimisega' }));
    expect(await screen.findByText(/lisanduvad etapis 5/)).toBeInTheDocument();
  });

  it('kuvab TARA tõrke avalehel', async () => {
    stubFetch([ok({ error: 'TARA_UNAVAILABLE' }, 503)]);
    renderApp();
    await userEvent.click(screen.getByRole('button', { name: 'Simuleeri TARA tõrget' }));
    expect(await screen.findByText('TARA mock ei vasta. Proovige hiljem uuesti.')).toBeInTheDocument();
  });

  it('kuvab tühistatud sisselogimise ja võrgutõrke', async () => {
    stubFetch([ok({ redirectUrl: '/tara-mock' }), ok({ error: 'AUTH_CANCELLED' }, 401), 'offline']);
    renderApp();
    await userEvent.click(screen.getByRole('button', { name: 'Logi sisse' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Tühista' }));
    expect(await screen.findByText('Sisselogimine katkestati.')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Jätka' }));
    expect(await screen.findByText('Ruuter ei vasta.')).toBeInTheDocument();
  });

  it('valib TARA mockis eIDAS-tunnuseta isiku', async () => {
    const fetchMock = stubFetch([ok({ error: 'EIDAS_IDENTIFIER_MISSING' }, 401)]);
    renderApp('/tara-mock');
    await userEvent.click(screen.getByRole('radio', { name: /ilma eIDAS/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Jätka' }));
    expect(await screen.findByText('eIDAS tunnus puudub, isikut ei saa tuvastada.')).toBeInTheDocument();
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ personCode: 'EE-NOEIDAS' });
  });

  it('profiil annab 401, kui sisse ei ole logitud', async () => {
    stubFetch([ok({ error: 'NOT_AUTHENTICATED' }, 401)]);
    renderApp('/profile');
    expect(await screen.findByText('Te ei ole sisse logitud.')).toBeInTheDocument();
  });

  it('ettevõte: tundmatu kood annab 404 ja dubleeriv kood 409 koos viitega', async () => {
    stubFetch([
      ok({ error: 'COMPANY_NOT_FOUND' }, 404),
      ok({ registryCode: '87654321', name: 'Juba AS', emtak: '1' }),
      ok({ error: 'REGISTRATION_EXISTS', existingRegistrationId: 'REG-0007' }, 409),
    ]);
    renderApp('/company');
    await userEvent.click(screen.getByRole('button', { name: 'Otsi äriregistrist' }));
    expect(await screen.findByText('Sellist ettevõtet äriregistris ei leitud.')).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText('Registrikood'), '87654321');
    await userEvent.click(screen.getByRole('button', { name: 'Otsi äriregistrist' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Jätka küsimustikuga' }));
    expect(await screen.findByText('Olemasolev registreering: REG-0007')).toBeInTheDocument();
    expect(screen.getByText('Selle ettevõtte registreering on juba olemas.')).toBeInTheDocument();
  });

  it('ettevõte: rolli taotluse viga peatab jätkamise', async () => {
    stubFetch([
      ok({ registryCode: '1', name: 'X', emtak: '1' }),
      ok({ available: true }),
      ok({ error: 'COMPANY_CODE_REQUIRED' }, 400),
    ]);
    renderApp('/company');
    await userEvent.click(screen.getByRole('button', { name: 'Otsi äriregistrist' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Jätka küsimustikuga' }));
    expect(await screen.findByText('Ettevõtte registrikood on kohustuslik.')).toBeInTheDocument();
    expect(getItem('company', null)).toBeNull();
  });

  it('küsimustik: Eesti tarnija kood on kohustuslik', async () => {
    stubFetch([tree, ok({ error: 'SUPPLIER_CODE_REQUIRED' }, 400)]);
    renderApp('/questionnaire');
    await screen.findByText('K2');
    await userEvent.click(screen.getAllByRole('radio', { name: 'Jah' })[1]);
    expect(screen.getByLabelText('Eesti tarnija registrikood')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Saada vastused' }));
    expect(await screen.findByText('Eesti tarnija registrikood on kohustuslik.')).toBeInTheDocument();
  });

  it('otsus: kohustus puudub näitab selgitust ja puuduvad vastused annavad 404', async () => {
    stubFetch([ok({ obligation: false, nextStep: 'NONE', explanation: 'Kohustus puudub' })]);
    renderApp('/result');
    expect(await screen.findByText('Kohustus puudub')).toBeInTheDocument();
    expect(screen.getByText('Registreerimine ei ole vajalik.')).toBeInTheDocument();
  });

  it('otsus: puuduvad vastused', async () => {
    stubFetch([ok({ error: 'ANSWERS_MISSING' }, 404)]);
    renderApp('/result');
    expect(await screen.findByText('Küsimustiku vastused puuduvad.')).toBeInTheDocument();
  });

  it('tundmatu aadress viib avalehele; roll ja lähtestus töötavad', async () => {
    renderApp('/mingi-asi');
    expect(screen.getByText('Tere tulemast')).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText('Demo roll'), 'supervisor');
    expect(getItem('role', null)).toBe('supervisor');
    await userEvent.click(screen.getByRole('button', { name: 'Lähtesta demo' }));
    expect(getItem('role', null)).toBeNull();
    expect(screen.getByLabelText('Demo roll')).toHaveValue('producer');
  });
});
