// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// How the RFSoC Book and this course fit together: chapter by chapter, and module by module. The
// map is built from each lesson's `rfsoc_book` front matter, so it grows with the course.
import React from 'react';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import bookJson from '@site/src/data/rfsoc-book.json';
import {catalog} from '@site/src/lib/catalog';
import {Module, PageHead} from '@site/src/components/reference';
import {codeOf, lessons, moduleNumber, useLessonPath, type Lesson} from '@site/src/components/reference/lib';
import styles from '@site/src/components/reference/book.module.css';

type Book = {
  url: string;
  repo: string;
  chapters: Record<string, string>;
  sets: Record<string, string>;
  notebooks: Record<string, {title: string; path: string}>;
};
const book = bookJson as Book;
const TITLE = 'Software Defined Radio with Zynq UltraScale+ RFSoC';
const paired = lessons.filter((l) => l.rfsoc_book?.chapters?.length || l.rfsoc_book?.notebooks?.length);
const chapters = Object.entries(book.chapters)
  .map(([n, title]) => ({n: Number(n), title, lessons: paired.filter((l) => l.rfsoc_book?.chapters?.includes(Number(n)))}))
  .sort((a, b) => a.n - b.n);
const courses = catalog.courses.map((c) => ({c, lessons: paired.filter((l) => l.course === c.id)})).filter((x) => x.lessons.length);

function LessonItem({l}: {l: Lesson}): React.ReactElement {
  const path = useLessonPath();
  const n = moduleNumber(l);
  return (
    <Link to={path(l.id)!}>
      <span className={styles.code}>
        {codeOf(l.course)}
        {n ? `.${n}` : ''}
      </span>{' '}
      {l.title}
    </Link>
  );
}
function Notebook({id}: {id: string}): React.ReactElement | null {
  const nb = book.notebooks[id];
  if (!nb) return null;
  return <Link href={`${book.repo}/blob/main/${nb.path}`}>{nb.title}</Link>;
}

export default function RfsocBook(): React.ReactElement {
  return (
    <Layout
      title="Learn with the RFSoC Book"
      description="A map from each chapter of Software Defined Radio with Zynq UltraScale+ RFSoC to the modules of this course, and back.">
      <main className="container margin-vert--lg">
        <PageHead title="Learn with the RFSoC Book">
          <p>
            <Link href={book.url}>
              <cite>{TITLE}</cite>
            </Link>
            , edited by Louise Crockett, David Northcote and Robert Stewart, is the best text on this subject. It is free to download. This page says
            which chapter to open with which module.
          </p>
        </PageHead>

        <div className={styles.prose}>
          <h2>What it is</h2>
          <p>
            Its own site and notebooks call it the RFSoC Book. Strathclyde Academic Media published it in 2023. The PDF is free from{' '}
            <Link href={book.url}>rfsocbook.com</Link>, and you can buy a printed copy. Its companion notebooks are on{' '}
            <Link href={book.repo}>GitHub</Link> under the BSD 3-Clause license, so you may use and change them. Most are about signals and run in
            plain Python. The ones that drive the converters need an RFSoC board with PYNQ.
          </p>
          <p>
            The repository asks for RFSoC-PYNQ 2.7 or later. We have not run every notebook on the image this course uses, so some may need a small
            fix.
          </p>

          <h2>How to use the two together</h2>
          <p>
            The book explains the radio: what a signal is, what sampling does to it, how modulation carries bits, and why an RFSoC suits all of that.
            This course makes you build it, test it and judge the result. They overlap in the middle, and that is the useful part: two explanations of
            one idea, written by different people, show you which bits you have really understood.
          </p>
          <ul>
            <li>
              <strong>New to signals.</strong> Read the chapter first, then do our module. Start with chapters 4, 5 and 9 beside{' '}
              <Module c="f5-rf-sampling" /> and <Module c="f4-dsp-for-fpgas" />.
            </li>
            <li>
              <strong>Comfortable with signals, new to FPGAs.</strong> Do our modules in order and keep the book for the days a result surprises you.
            </li>
            <li>
              <strong>Want to build a radio.</strong> The book goes much further than we do into communications. Chapters 6, 7, 14 and 16 to 19 are
              where to go after <Module c="c240-applications" />.
            </li>
          </ul>
          <p>
            We point to the book and do not reproduce it. Its text and figures belong to its authors. If one of our explanations and one of its
            chapters seem to disagree, check the definition and the units first. If they still disagree, tell us.
          </p>
        </div>

        <h2 id="chapters">From the book to the course</h2>
        <div className={styles.rows}>
          {chapters.map((c) => (
            <section key={c.n} className={styles.row} aria-label={`Chapter ${c.n}`}>
              <h3>
                <span className={styles.num}>{c.n}</span>
                <span>{c.title}</span>
              </h3>
              {c.lessons.length ? (
                <ul>
                  {c.lessons.map((l) => (
                    <li key={l.id}>
                      <LessonItem l={l} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p>No module leans on this chapter. Read it for its own sake.</p>
              )}
            </section>
          ))}
        </div>

        <h2 id="modules">From the course to the book</h2>
        {courses.map(({c, lessons: ls}) => (
          <section key={c.id} className={styles.course}>
            <h3>
              <span className={styles.code}>{c.code}</span> {c.title}
            </h3>
            {ls.map((l) => {
              const r = l.rfsoc_book!;
              return (
                <div key={l.id} className={styles.pair}>
                  <p>
                    <LessonItem l={l} />
                  </p>
                  <div>
                    <p>
                      {r.chapters?.length
                        ? `${r.chapters.length > 1 ? 'Chapters' : 'Chapter'} ${r.chapters.map((n) => `${n}, ${book.chapters[String(n)]}`).join('; ')}. `
                        : ''}
                      {r.notebooks?.length ? (
                        <>
                          {r.notebooks.length > 1 ? 'Notebooks ' : 'Notebook '}
                          {r.notebooks.map((n, i) => (
                            <React.Fragment key={n}>
                              {i > 0 && ', '}
                              <Notebook id={n} />
                            </React.Fragment>
                          ))}
                          .
                        </>
                      ) : null}
                    </p>
                    {r.note && <p className={styles.note}>{r.note}</p>}
                  </div>
                </div>
              );
            })}
          </section>
        ))}
        {courses.length === 0 && <p>The modules name their chapters as they are written. None do yet.</p>}

        <h2 id="notebooks">The companion notebooks</h2>
        <div className={styles.rows}>
          {Object.entries(book.sets).map(([s, title]) => (
            <section key={s} className={styles.row} aria-label={`Notebook set ${s}`}>
              <h3>
                <span className={styles.num}>{s}</span>
                <span>{title}</span>
              </h3>
              <ul>
                {Object.entries(book.notebooks)
                  .filter(([id]) => id.startsWith(s))
                  .map(([id]) => (
                    <li key={id}>
                      <Notebook id={id} />
                    </li>
                  ))}
              </ul>
            </section>
          ))}
        </div>
      </main>
    </Layout>
  );
}
