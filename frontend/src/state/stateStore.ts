// Mocki olek elab brauseri sessionStorage'is (TK 3.4). Ruuter ei hoia olekut.
// Kõik võtmed saavad eesliite, et reset ei puutuks teisi rakendusi samas päritolus.
const PREFIX = 'epr:';

export function getItem<T>(key: string, fallback: T): T {
  const raw = sessionStorage.getItem(PREFIX + key);
  if (raw === null) return fallback;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export function setItem<T>(key: string, value: T): void {
  sessionStorage.setItem(PREFIX + key, JSON.stringify(value));
}

export function updateItem<T>(key: string, fallback: T, update: (current: T) => T): T {
  const next = update(getItem(key, fallback));
  setItem(key, next);
  return next;
}

export function removeItem(key: string): void {
  sessionStorage.removeItem(PREFIX + key);
}

// „Lähtesta demo": kustuta kõik mocki võtmed.
export function resetAll(): void {
  const keys: string[] = [];
  for (let i = 0; i < sessionStorage.length; i += 1) {
    const key = sessionStorage.key(i);
    if (key?.startsWith(PREFIX)) keys.push(key);
  }
  keys.forEach((key) => sessionStorage.removeItem(key));
}
