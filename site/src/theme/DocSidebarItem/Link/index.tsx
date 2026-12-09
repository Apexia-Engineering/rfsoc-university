// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Sidebar links get a check mark once their lesson is marked done in this browser.
import React from 'react';
import Link from '@theme-original/DocSidebarItem/Link';
import type LinkType from '@theme/DocSidebarItem/Link';
import type {WrapperProps} from '@docusaurus/types';
import {useProgress} from '@site/src/lib/progress';

type Props = WrapperProps<typeof LinkType>;

export default function LinkWrapper(props: Props): React.ReactElement {
  const {done} = useProgress();
  const docId = (props.item as {docId?: string}).docId;
  const isDone = Boolean(docId && done[docId]);
  const item = isDone ? {...props.item, className: `${props.item.className ?? ''} apx-done`.trim()} : props.item;
  return <Link {...props} item={item} />;
}
