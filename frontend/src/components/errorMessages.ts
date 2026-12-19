const MESSAGES: Record<string, string> = {
  TARA_UNAVAILABLE: 'TARA mock ei vasta. Proovige hiljem uuesti.',
  AUTH_CANCELLED: 'Sisselogimine katkestati.',
  EIDAS_IDENTIFIER_MISSING: 'eIDAS tunnus puudub, isikut ei saa tuvastada.',
  NOT_AUTHENTICATED: 'Te ei ole sisse logitud.',
  COMPANY_CODE_REQUIRED: 'Ettevõtte registrikood on kohustuslik.',
  COMPANY_NOT_FOUND: 'Sellist ettevõtet äriregistris ei leitud.',
  REGISTRATION_EXISTS: 'Selle ettevõtte registreering on juba olemas.',
  SUPPLIER_CODE_REQUIRED: 'Eesti tarnija registrikood on kohustuslik.',
  ANSWERS_MISSING: 'Küsimustiku vastused puuduvad.',
  CLASSIFIER_UNAVAILABLE: 'Klassifikaator ei vasta.',
};

export function messageFor(code: string | undefined, status: number): string {
  if (status === 0) return 'Ruuter ei vasta.';
  return (code && MESSAGES[code]) || `Viga ${status}${code ? `: ${code}` : ''}`;
}
