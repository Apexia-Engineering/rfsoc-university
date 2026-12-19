// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Typed access to catalog.yaml and toolchains/versions.yaml (exported as JSON by tools/catalog.py).
import catalogJson from '@site/src/data/catalog.json';
import versionsJson from '@site/src/data/versions.json';

export type Course = {
  id: string;
  code: string;
  title: string;
  group: string;
  phase: number;
  status: 'planned' | 'drafting' | 'review' | 'published';
  hardware: string;
  board_optional?: boolean;
  tools: string[];
  needs: string[];
  texts?: string[];
  summary: string;
  modules: string[];
};
export type Group = {id: string; title: string; blurb: string};
export type Text = {
  title: string;
  authors: string;
  edition: string;
  url: string;
  license: string;
  may_adapt: boolean;
  /** One line for the Sources box on each page that draws on the text. */
  credit?: string;
};
export type Tool = {label: string; version: string; note?: string; host?: string; [k: string]: unknown};

export const catalog = catalogJson as unknown as {
  program: {name: string; publisher: string; tagline: string};
  groups: Group[];
  courses: Course[];
  texts: Record<string, Text>;
};
export const versions = versionsJson as unknown as {as_of: string; tools: Record<string, Tool>};

export const courseById = (id: string): Course | undefined => catalog.courses.find((c) => c.id === id);

export const HARDWARE: Record<string, string> = {
  none: 'None (simulation only)',
  rfsoc4x2: 'RFSoC 4x2',
  'zcu208-216': 'ZCU208 or ZCU216',
  'rfsoc4x2-or-zcu216': 'RFSoC 4x2 or ZCU216',
};

export const STATUS: Record<Course['status'], string> = {
  planned: 'Planned',
  drafting: 'Being written',
  review: 'In review',
  published: 'Published',
};

export const toolLabel = (key: string): string => {
  const t = versions.tools[key];
  return t ? `${t.label} ${t.version}` : key;
};
