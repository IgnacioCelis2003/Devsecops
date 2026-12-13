export default function setupAuthInterceptor(apiClient) {
  apiClient.interceptors.request.use((config) => {
    const token = localStorage.getItem('token');

    const excludedRoutes = ['/auth/login'];

    const shouldExclude = excludedRoutes.includes(config.url);

    if (token && !shouldExclude) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    return config;
  });

  if (apiClient.interceptors.response) {
    apiClient.interceptors.response.use(
      (response) => response,
      (error) => {
        const status = error?.response?.status;
        const url = error?.config?.url || '';
        const isLoginRequest = url.includes('/auth/login');

        if (status === 401 && !isLoginRequest) {
          localStorage.removeItem('token');
          localStorage.removeItem('username');
          localStorage.removeItem('role');
          localStorage.removeItem('must_change_password');
          if (
            typeof window !== 'undefined' &&
            window.location &&
            window.location.pathname !== '/login' &&
            window.location.pathname !== '/'
          ) {
            window.location.assign('/login');
          }
        }
        return Promise.reject(error);
      }
    );
  }
}
