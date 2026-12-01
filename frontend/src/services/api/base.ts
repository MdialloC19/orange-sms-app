import axios, { AxiosInstance, AxiosRequestConfig } from 'axios';
import { ApiResponse } from '../../types/api';

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error) && typeof error.response?.data?.detail === 'string') {
    return error.response.data.detail;
  }
  return error instanceof Error ? error.message : 'Une erreur est survenue';
}

class BaseApiService {
  protected api: AxiosInstance;
  
  constructor() {
    this.api = axios.create({
      baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1',
      headers: {
        'Content-Type': 'application/json',
      },
    });
    
    this.setupInterceptors();
  }
  
  private setupInterceptors() {
    this.api.interceptors.request.use(
      (config) => {
        const token = localStorage.getItem('token');
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );
    
    this.api.interceptors.response.use(
      (response) => response,
      async (error) => {
        const originalRequest = error.config;
        
        const isLoginOrSignup = originalRequest?.url === '/auth/login/access-token'
          || originalRequest?.url === '/auth/signup';
        if (error.response?.status === 401 && !isLoginOrSignup) {
          localStorage.removeItem('token');
          localStorage.removeItem('user');
          window.location.href = '/login';
        }
        // Preserve the AxiosError so auth and API helpers can read its status/detail.
        return Promise.reject(error);
      }
    );
  }
  
  protected async get<T>(url: string, config?: AxiosRequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.api.get<T>(url, config);
      return {
        data: response.data,
        success: true
      };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error)
      };
    }
  }
  
  protected async post<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.api.post<T>(url, data, config);
      return {
        data: response.data,
        success: true
      };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error)
      };
    }
  }
  
  protected async put<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.api.put<T>(url, data, config);
      return {
        data: response.data,
        success: true
      };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error)
      };
    }
  }
  
  protected async delete<T>(url: string, config?: AxiosRequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.api.delete<T>(url, config);
      return {
        data: response.data,
        success: true
      };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error)
      };
    }
  }
}

export default BaseApiService;
