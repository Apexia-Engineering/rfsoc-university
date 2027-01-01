// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Wraps every doc page:
//   - a lesson whose front matter lists `tools` gets its version stamp above the title
//     (`board_check`, `tool_check` and `engineer_review: pending` say what has not been checked);
//   - `weight` and `matters` say how much the lesson matters, `rfsoc_book` where the RFSoC Book covers it;
//   - every lesson (not a course overview) gets the mark-done control at its end
//     and is remembered as the last lesson visited.
import React, {useEffect} from 'react';
import Content from '@theme-original/DocItem/Content';
import type ContentType from '@theme/DocItem/Content';
import type {WrapperProps} from '@docusaurus/types';
import {useDoc} from '@docusaurus/plugin-content-docs/client';
import ToolStamp from '@site/src/components/ToolStamp';
import {BookNote, Matters, type BookRef, type Weight} from '@site/src/components/LessonFoot';
import DoneButton from '@site/src/components/DoneButton';
import {setLast} from '@site/src/lib/progress';

type Props = WrapperProps<typeof ContentType>;

export default function ContentWrapper(props: Props): React.ReactElement {
  const {frontMatter, metadata} = useDoc();
  const fm = frontMatter as {
    tools?: string[];
    board_check?: string;
    tool_check?: string;
    engineer_review?: string;
    weight?: Weight;
    matters?: string;
    rfsoc_book?: BookRef;
  };
  const tools = fm.tools ?? [];
  const pending = fm.board_check === 'pending';
  const isLesson = !metadata.id.endsWith('/index');

  useEffect(() => {
    if (isLesson) {
      setLast({id: metadata.id, title: metadata.title, permalink: metadata.permalink, at: Date.now()});
    }
  }, [isLesson, metadata.id, metadata.title, metadata.permalink]);

  // Offer "Next" only when the next lesson is in the same course.
  const course = metadata.id.split('/')[0];
  const at = metadata.permalink.indexOf(`/${course}/`);
  const coursePrefix = at >= 0 ? metadata.permalink.slice(0, at + course.length + 2) : null;
  const next =
    metadata.next && coursePrefix && metadata.next.permalink.startsWith(coursePrefix)
      ? {permalink: metadata.next.permalink, title: metadata.next.title}
      : undefined;

  return (
    <>
      <ToolStamp
        tools={tools}
        pending={pending}
        toolPending={fm.tool_check === 'pending'}
        reviewPending={fm.engineer_review === 'pending'}
      />
      <Matters weight={fm.weight} matters={fm.matters} />
      <Content {...props} />
      <BookNote refs={fm.rfsoc_book} />
      {isLesson && <DoneButton docId={metadata.id} next={next} />}
    </>
  );
}
