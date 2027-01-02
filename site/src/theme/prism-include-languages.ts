// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Prism has no grammar for SystemVerilog or for constraint files, so point them at
// the closest ones it has. Everything else is the Docusaurus default.
import original from '@theme-original/prism-include-languages';
import type * as PrismNamespace from 'prismjs';

const ALIASES: Record<string, string> = {
  systemverilog: 'verilog',
  sv: 'verilog',
  xdc: 'tcl',
};

export default function prismIncludeLanguages(Prism: typeof PrismNamespace): void {
  original(Prism);
  for (const [name, target] of Object.entries(ALIASES)) {
    if (!Prism.languages[name] && Prism.languages[target]) Prism.languages[name] = Prism.languages[target];
  }
}
