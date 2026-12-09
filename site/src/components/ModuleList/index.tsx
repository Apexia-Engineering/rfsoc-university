// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// A course's planned modules, numbered, from catalog.yaml. A module whose lesson
// is written links to it: lesson N is the page whose sidebar label starts "N.".
import React from 'react';
import Link from '@docusaurus/Link';
import {useDocsSidebar} from '@docusaurus/plugin-content-docs/client';
import type {PropSidebarItem} from '@docusaurus/plugin-content-docs';
import {courseById} from '@site/src/lib/catalog';
import styles from './styles.module.css';

/** Map "module number" to lesson URL for one course, read from the sidebar. */
function useLessonLinks(courseId: string): Map<number, string> {
  let items: PropSidebarItem[] = [];
  try {
    items = useDocsSidebar()?.items ?? [];
  } catch {
    items = []; // rendered outside the docs, where there is no sidebar
  }
  const links = new Map<number, string>();
  const visit = (list: PropSidebarItem[], inCourse: boolean) => {
    for (const it of list) {
      if (it.type === 'category') {
        const isCourse = it.href !== undefined && it.href.replace(/\/$/, '').endsWith(`/${courseId}`);
        visit(it.items, inCourse || isCourse);
      } else if (it.type === 'link' && inCourse) {
        const m = /^(\d+)\.\s/.exec(it.label);
        if (m) links.set(Number(m[1]), it.href);
      }
    }
  };
  visit(items, false);
  return links;
}

export default function ModuleList({id}: {id: string}): React.ReactElement | null {
  const c = courseById(id);
  const links = useLessonLinks(id);
  if (!c) return null;
  return (
    <ol className={styles.list}>
      {c.modules.map((m, i) => {
        const href = links.get(i + 1);
        return (
          <li key={m}>
            <span className={styles.num}>{String(i + 1).padStart(2, '0')}</span>
            {href ? (
              <Link to={href} className={styles.link}>
                {m}
              </Link>
            ) : (
              <span className={styles.planned}>{m}</span>
            )}
          </li>
        );
      })}
    </ol>
  );
}
