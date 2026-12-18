// Rollid (TK 6.3). Roll on demonstratsioon: see saadetakse päisena x-role, mitte ei autoriseeri.
export const ROLES = [
  { code: 'producer', label: 'Tootja' },
  { code: 'community', label: 'TVO / TKO' },
  { code: 'authorised-rep', label: 'Volitatud esindaja' },
  { code: 'registrar-chief', label: 'Registripidaja peakasutaja' },
  { code: 'registrar-viewer', label: 'Registripidaja vaatleja' },
  { code: 'supervisor', label: 'Järelevalve' },
] as const;
