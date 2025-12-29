// Environment de production
// En production, l'URL sera remplacée dynamiquement par docker-entrypoint.sh via window.__env
export const environment = {
  production: true,
  apiBaseUrl: 'https://instagram-scraping-scoring.qxy.fr/api/instagram_scoring',
};