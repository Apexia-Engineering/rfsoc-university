import base from './docusaurus.config';
const c: any = {...base, onBrokenLinks: 'ignore', onBrokenAnchors: 'ignore', future: {...(base as any).future}};
const preset = (base.presets as any)[0];
c.presets = [[preset[0], {...preset[1], docs: {path: '/tmp/refpages/courses', routeBasePath: 'courses', remarkPlugins: preset[1].docs.remarkPlugins, rehypePlugins: preset[1].docs.rehypePlugins}}]];
c.themes = ['@docusaurus/theme-mermaid'];
c.themeConfig = {...(base.themeConfig as any), navbar: {...(base.themeConfig as any).navbar, items: (base.themeConfig as any).navbar.items.filter((i: any) => i.type !== 'docSidebar')}};
if (process.env.STRESS) c.plugins = [() => ({name: 'stress', configureWebpack: () => ({resolve: {alias: Object.fromEntries(['limits', 'glossary', 'questions'].map((n) => [`@site/src/data/${n}.json`, `/tmp/refpages/data/${n}.json`]))}})})];
export default c;
