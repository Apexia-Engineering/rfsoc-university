// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// What every lesson says about itself, from its front matter:
//   weight: core | useful | reference, with `matters`   how much this matters, above the title
//   rfsoc_book: {chapters, notebooks, note}             where the RFSoC Book covers it, at the foot
import React from 'react';
import Link from '@docusaurus/Link';
import book from '@site/src/data/rfsoc-book.json';
import styles from './styles.module.css';

export type Weight = 'core' | 'useful' | 'reference';
export const WEIGHT: Record<Weight, string> = {core: 'Must know', useful: 'Good to know', reference: 'Look it up'};

export function Matters({weight, matters}: {weight?: Weight; matters?: string}): React.ReactElement | null {
  if (!weight) return null;
  return (
    <p className={styles.matters}>
      <span className={`${styles.pill} ${styles[`w_${weight}`]}`}>{WEIGHT[weight]}</span>
      {matters}
    </p>
  );
}

export type BookRef = {chapters?: number[]; notebooks?: string[]; note?: string};
type Book = {url: string; repo: string; chapters: Record<string, string>; notebooks: Record<string, {title: string; path: string}>};

export function BookNote({refs}: {refs?: BookRef}): React.ReactElement | null {
  if (!refs || !(refs.chapters?.length || refs.notebooks?.length)) return null;
  const b = book as Book;
  return (
    <aside className={styles.book} aria-label="Read alongside">
      <p className={styles.label}>Read alongside</p>
      <p>
        <Link href={b.url}>
          <cite>Software Defined Radio with Zynq UltraScale+ RFSoC</cite>
        </Link>{' '}
        (Crockett, Northcote and Stewart, 2023, free to download)
        {refs.chapters?.length ? (
          <>
            , {refs.chapters.length > 1 ? 'chapters' : 'chapter'}{' '}
            {refs.chapters.map((c, i) => (
              <React.Fragment key={c}>
                {i > 0 && (i === refs.chapters!.length - 1 ? ' and ' : ', ')}
                {c} ({b.chapters[String(c)]})
              </React.Fragment>
            ))}
          </>
        ) : null}
        .{refs.note && ` ${refs.note}`}
      </p>
      {refs.notebooks?.length ? (
        <p>
          Its notebooks:{' '}
          {refs.notebooks.map((n, i) => (
            <React.Fragment key={n}>
              {i > 0 && ', '}
              <Link href={`${b.repo}/blob/main/${b.notebooks[n].path}`}>{b.notebooks[n].title}</Link>
            </React.Fragment>
          ))}
          .
        </p>
      ) : null}
    </aside>
  );
}
