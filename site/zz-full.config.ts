import base from './docusaurus.config';
const c: any = {...base, onBrokenLinks: 'warn', onBrokenAnchors: 'warn'};
c.plugins = [...((base as any).plugins ?? []), () => ({name: 'raw-json', configureWebpack: (_c: any, _s: any, u: any) => ({plugins: [new u.currentBundler.instance.NormalModuleReplacementPlugin(/^!!raw-loader!.*\.json$/, (r: any) => {r.request = `raw.js!=!${r.request}`;})]})})];
export default c;
