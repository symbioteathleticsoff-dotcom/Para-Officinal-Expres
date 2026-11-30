const rawOrigin = process.env.EXPRESS_PREVIEW_API_ORIGIN;
const origin = rawOrigin ? new URL(rawOrigin) : null;

if (origin && (origin.protocol !== 'https:' || origin.username || origin.password ||
    origin.pathname !== '/' || origin.search || origin.hash)) {
  throw new Error('EXPRESS_PREVIEW_API_ORIGIN must be an HTTPS origin.');
}

const orderRoutes = ['workspace', 'search', 'conversations', 'message', 'interpret', 'intentions', 'confirm', 'transcribe'];

export const config = {
  framework: null,
  buildCommand: 'sh deployment/build-vercel-preview.sh',
  outputDirectory: '.vercel-preview',
  functions: {'api/index.py': {excludeFiles: '{preview-catalogue.csv,catalogue-photo/**,.vercel-preview/**,data/**,deployment/**}'}},
  rewrites: origin ? [
    ...orderRoutes.map(route => ({
      source: '/api/' + route,
      destination: origin.origin + '/api/' + route,
    })),
    {source: '/catalogue-photo/:name', destination: origin.origin + '/catalogue-photo/:name'},
  ] : orderRoutes.map(route => ({
    source: '/api/' + route,
    destination: '/api/index?expressRoute=' + route,
  })),
};
