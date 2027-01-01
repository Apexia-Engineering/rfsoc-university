import base from './docusaurus.config';
const c: any = {...base, onBrokenLinks: 'ignore'};
const preset = (base.presets as any)[0];
c.presets = [[preset[0], {...preset[1], docs: {...preset[1].docs, path: '/tmp/ex/courses', sidebarPath: undefined, exclude: [], sidebarItemsGenerator: undefined, editUrl: undefined}, pages: false}]];
delete c.presets[0][1].docs.sidebarItemsGenerator;
delete c.presets[0][1].docs.sidebarPath;
c.themes = ['@docusaurus/theme-mermaid'];
c.themeConfig = {...(base.themeConfig as any), navbar: {title: 'Test'}, footer: undefined};
export default c;
