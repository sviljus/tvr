import { getItem, removeItem, resetAll, setItem, updateItem } from './stateStore';

describe('stateStore', () => {
  it('returns the fallback when the key is missing', () => {
    expect(getItem('x', 5)).toBe(5);
  });

  it('stores and reads JSON values', () => {
    setItem('reg', { id: 'R-1', status: 'DRAFT' });
    expect(getItem('reg', null)).toEqual({ id: 'R-1', status: 'DRAFT' });
  });

  it('returns the fallback for corrupt JSON', () => {
    sessionStorage.setItem('epr:bad', '{not json');
    expect(getItem('bad', 'fallback')).toBe('fallback');
  });

  it('updates a value from the current one', () => {
    setItem('n', 1);
    expect(updateItem('n', 0, (n) => n + 1)).toBe(2);
    expect(getItem('n', 0)).toBe(2);
  });

  it('updates from the fallback when the key is missing', () => {
    expect(updateItem('fresh', 10, (n) => n + 1)).toBe(11);
  });

  it('removes one key', () => {
    setItem('a', 1);
    removeItem('a');
    expect(getItem('a', 0)).toBe(0);
  });

  it('resetAll removes only epr keys', () => {
    setItem('a', 1);
    sessionStorage.setItem('other', 'keep');
    resetAll();
    expect(getItem('a', 0)).toBe(0);
    expect(sessionStorage.getItem('other')).toBe('keep');
  });
});
