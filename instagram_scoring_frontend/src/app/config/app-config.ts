export interface AppConfig {
  apiBaseUrl: string;
}

declare global {
  interface Window {
    APP_CONFIG?: AppConfig;
  }
}

export const defaultConfig: AppConfig = {
  apiBaseUrl: 'http://localhost:8081/api/instagram_scoring',
};
