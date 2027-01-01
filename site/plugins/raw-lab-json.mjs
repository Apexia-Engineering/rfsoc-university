// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Lets a lesson show a lab's JSON file as text with `!!raw-loader!./labs/x/y.json`.
// The bundler treats every .json file as data, after the loaders have run, so the text
// that raw-loader makes would be parsed as JSON and fail. JSON under a lab folder is only
// ever shown, never used as data, so read it as the module raw-loader writes.
// Figures and timing puzzles live in figures/ and exercises/ and stay data.
export default function rawLabJson() {
  return {
    name: 'raw-lab-json',
    configureWebpack() {
      return {module: {rules: [{test: /[\\/]courses[\\/][^\\/]+[\\/]labs[\\/].*\.json$/, type: 'javascript/auto'}]}};
    },
  };
}
