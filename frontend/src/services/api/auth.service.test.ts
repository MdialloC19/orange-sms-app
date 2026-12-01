import axios, { AxiosError, type AxiosAdapter, type AxiosResponse } from 'axios';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthService } from './auth.service';

describe('authentication API and expired sessions', () => {
  const originalAdapter = axios.defaults.adapter;
  let storage: Map<string, string>;
  let reply: { status: number; data: unknown };
  let request: Parameters<AxiosAdapter>[0] | undefined;
  let service: AuthService;

  beforeEach(() => {
    storage = new Map();
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => storage.get(key) ?? null,
      setItem: (key: string, value: string) => storage.set(key, value),
      removeItem: (key: string) => storage.delete(key),
    });
    vi.stubGlobal('window', { location: { href: '' } });
    reply = { status: 200, data: {} };
    request = undefined;
    axios.defaults.adapter = async (config) => {
      request = config;
      const response: AxiosResponse = {
        ...reply, statusText: '', headers: {}, config,
      };
      if (reply.status >= 400) {
        throw new AxiosError('Request failed', 'ERR_BAD_REQUEST', config, undefined, response);
      }
      return response;
    };
    service = new AuthService();
  });

  afterEach(() => {
    axios.defaults.adapter = originalAdapter;
    vi.unstubAllGlobals();
  });

  it('sends an OAuth form and stores the token only after a successful login', async () => {
    reply.data = { access_token: 'test-token', token_type: 'bearer' };
    const result = await service.login({ username: 'test@example.com', password: 'a&b=c' });
    expect(result.success).toBe(true);
    expect(storage.get('token')).toBe('test-token');
    expect(request?.headers.get('Content-Type')).toBe('application/x-www-form-urlencoded');
    expect(new URLSearchParams(request?.data).get('password')).toBe('a&b=c');
  });

  it('shows a rejected login without redirecting or storing a token', async () => {
    reply = { status: 401, data: { detail: 'Identifiants incorrects' } };
    const result = await service.login({ username: 'test@example.com', password: 'wrong-password' });
    expect(result).toEqual({ success: false, message: 'Identifiants incorrects' });
    expect(storage.has('token')).toBe(false);
    expect(window.location.href).toBe('');
  });

  it('preserves signup errors instead of reporting a successful registration', async () => {
    reply = { status: 400, data: { detail: 'Cet email existe déjà' } };
    const result = await service.signup({ email: 'test@example.com', password: 'test-password' });
    expect(result).toEqual({ success: false, message: 'Cet email existe déjà' });
  });

  it('clears an expired protected session, preserves its error, and redirects to login', async () => {
    storage.set('token', 'expired-token');
    storage.set('user', '{}');
    reply = { status: 401, data: { detail: 'Session expirée' } };
    const result = await service.getCurrentUser();
    expect(request?.headers.get('Authorization')).toBe('Bearer expired-token');
    expect(result).toEqual({ success: false, message: 'Session expirée' });
    expect(storage.size).toBe(0);
    expect(window.location.href).toBe('/login');
  });
});
