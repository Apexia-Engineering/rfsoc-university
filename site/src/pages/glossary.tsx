// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Every term defined in the courses, in plain words.
import React from 'react';
import Layout from '@theme/Layout';
import useBrokenLinks from '@docusaurus/useBrokenLinks';
import glossary from '@site/src/data/glossary.json';

type T = {id: string; term: string; short: string; aliases?: string[]};

export default function Glossary(): React.ReactElement {
  const terms = (Object.values(glossary) as T[]).sort((a, b) => a.term.localeCompare(b.term, 'en', {sensitivity: 'base'}));
  const links = useBrokenLinks();
  terms.forEach((t) => links.collectAnchor(t.id));
  return (
    <Layout title="Glossary" description="RFSoC, FPGA, RF and DSP terms in plain words.">
      <main className="container margin-vert--lg">
        <h1>Glossary</h1>
        <dl>
          {terms.map((t) => (
            <div key={t.id} id={t.id}>
              <dt>{t.term}</dt>
              <dd>{t.short}</dd>
            </div>
          ))}
        </dl>
      </main>
    </Layout>
  );
}
