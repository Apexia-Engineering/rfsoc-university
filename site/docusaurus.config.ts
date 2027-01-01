// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
import fs from 'node:fs';
import path from 'node:path';
import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import registry from './plugins/registry.mjs';
import rawLabJson from './plugins/raw-lab-json.mjs';

// Placeholders until the repository and domain are decided. Override in CI with
// SITE_URL, BASE_URL and REPO_URL rather than editing this file.
const SITE_URL = process.env.SITE_URL ?? 'https://university.apexia-us.com';
const BASE_URL = process.env.BASE_URL ?? '/';
const REPO_URL = process.env.REPO_URL ?? 'https://github.com/Apexia-Engineering/rfsoc-university';
// Learner profiles (supabase/README.md). Both values are public by design: the publishable key
// only reaches what Row Level Security allows. Leave either empty to switch profiles off.
// Project rfsoc-university, organization Apexia, East US.
const SUPABASE_URL = process.env.SUPABASE_URL ?? 'https://sswkuamjuifalywjngmu.supabase.co';
const SUPABASE_PUBLISHABLE_KEY = process.env.SUPABASE_PUBLISHABLE_KEY ?? 'sb_publishable_t7imvH-IuXmdskXIKexH1w_KZf6iXkN';

// The Reference menu, in the navbar and the footer. The explorers page joins once it exists.
const hasPage = (name: string) => ['.tsx', '.mdx', '.md', '/index.tsx', '/index.mdx', '/index.md'].some((e) => fs.existsSync(path.join(__dirname, 'src/pages', name + e)));
const REFERENCE = [
  {to: '/limits', label: 'Left and right limits'},
  {to: '/judging-results', label: 'How to judge a result'},
  ...(hasPage('explore') ? [{to: '/explore', label: 'Explorers'}] : []),
  {to: '/glossary', label: 'Glossary'},
  {to: '/interview', label: 'Interview questions'},
  {to: '/rfsoc-book', label: 'Learn with the RFSoC Book'},
  {to: '/what-matters', label: 'What matters for a job'},
  {to: '/without-a-board', label: 'Learn without buying a board'},
  {to: '/capstone', label: 'The Tier 1 capstone'},
];

const config: Config = {
  title: 'RFSoC University',
  tagline: 'From your first line of HDL to multi-board, phase-coherent RFSoC systems.',
  favicon: 'img/favicon.svg',

  future: {
    v4: true,
  },

  url: SITE_URL,
  baseUrl: BASE_URL,
  trailingSlash: false,

  customFields: {
    repoUrl: REPO_URL,
    repoSlug: REPO_URL.replace(/^https:\/\/github\.com\//, ''),
    supabaseUrl: SUPABASE_URL,
    supabasePublishableKey: SUPABASE_PUBLISHABLE_KEY,
  },

  onBrokenLinks: 'throw',
  markdown: {
    mermaid: true,
    hooks: {
      onBrokenMarkdownLinks: 'throw',
    },
  },

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      {
        docs: {
          // Lessons live next to their labs in the repository root, not in site/.
          path: '../courses',
          routeBasePath: 'courses',
          sidebarPath: './sidebars.ts',
          // Each course's overview is already its sidebar category's link. Listing it
          // again among the lessons made Next on the overview point back to itself.
          async sidebarItemsGenerator({defaultSidebarItemsGenerator, ...args}) {
            const items = await defaultSidebarItemsGenerator(args);
            return items.filter((item) => !(item.type === 'doc' && item.id.endsWith('/index')));
          },
          exclude: ['**/labs/**', '_template/**', '**/README.md'],
          editUrl: `${REPO_URL}/edit/main/courses/`,
          showLastUpdateTime: false,
          remarkPlugins: [remarkMath, registry],
          rehypePlugins: [rehypeKatex],
        },
        blog: false,
        // The reference pages are MDX too: same maths, same <Term>, <Limits> and <Ask>.
        pages: {
          remarkPlugins: [remarkMath, registry],
          rehypePlugins: [rehypeKatex],
        },
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  plugins: [rawLabJson],
  themes: [
    '@docusaurus/theme-mermaid',
    [
      '@easyops-cn/docusaurus-search-local',
      {
        hashed: true,
        docsRouteBasePath: 'courses',
        docsDir: '../courses',
        indexBlog: false,
        highlightSearchTermsOnTargetPage: true,
      },
    ],
  ],

  stylesheets: [
    {
      href: 'https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css',
      type: 'text/css',
      crossorigin: 'anonymous',
    },
  ],

  themeConfig: {
    // Link preview for every page (Open Graph and X). Course pages override it with
    // their own card in front matter. Regenerate with site/social/render.py.
    image: 'img/social/default.png',
    metadata: [
      // Every card is 1200 x 630, so link previews can lay them out before loading.
      {property: 'og:image:width', content: '1200'},
      {property: 'og:image:height', content: '630'},
      {property: 'og:site_name', content: 'RFSoC University by Apexia'},
    ],
    colorMode: {
      respectPrefersColorScheme: true,
    },
    navbar: {
      title: 'RFSoC University',
      logo: {
        alt: 'Apexia',
        src: 'img/apexia-mark-black.svg',
        srcDark: 'img/favicon.svg',
        width: 22,
        height: 22,
      },
      items: [
        {type: 'docSidebar', sidebarId: 'courses', position: 'left', label: 'Courses'},
        {to: '/courses/s1-free-sim-tools/smoke-test', label: 'First lab', position: 'left'},
        {
          type: 'dropdown',
          label: 'Reference',
          position: 'left',
          items: REFERENCE,
        },
        {href: REPO_URL, label: 'GitHub', position: 'right'},
        {type: 'custom-account', position: 'right'},
      ],
    },
    footer: {
      style: 'dark',
      links: [
        {
          title: 'Start',
          items: [
            {label: 'S1 Free simulation toolchain', to: '/courses/s1-free-sim-tools'},
            {label: '101 First light', to: '/courses/c101-first-light'},
            {label: 'F2 VHDL', to: '/courses/f2-vhdl'},
          ],
        },
        {title: 'Reference', items: REFERENCE},
        {
          title: 'Project',
          items: [
            {label: 'Contribute', href: `${REPO_URL}/blob/main/CONTRIBUTING.md`},
            {label: 'Style guide', href: `${REPO_URL}/blob/main/STYLE.md`},
            {label: 'Report a problem', href: `${REPO_URL}/issues/new/choose`},
            {label: 'Your profile', to: '/account'},
            {label: 'Privacy', to: '/privacy'},
          ],
        },
        {
          title: 'Apexia',
          items: [{label: 'apexia-us.com', href: 'https://apexia-us.com'}],
        },
      ],
      copyright:
        'CLARITY BEYOND THE NOISE · Lessons CC BY-SA 4.0 · Code MIT · Published by Apexia LLC, Palm Bay, Florida · Not affiliated with AMD',
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
      additionalLanguages: ['vhdl', 'verilog', 'tcl', 'bash', 'python', 'yaml', 'makefile', 'c', 'cpp', 'json', 'ini', 'docker', 'matlab', 'powershell', 'diff'],
    },
    mermaid: {
      theme: {light: 'neutral', dark: 'dark'},
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
