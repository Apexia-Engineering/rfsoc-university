// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Components every lesson can use without importing them.
import MDXComponents from '@theme-original/MDXComponents';
import CourseMeta from '@site/src/components/CourseMeta';
import ModuleList from '@site/src/components/ModuleList';
import ToolStamp from '@site/src/components/ToolStamp';
import CounterPlayground from '@site/src/components/CounterPlayground';
import RfInstrument from '@site/src/components/RfInstrument';
import Quiz from '@site/src/components/Quiz';
import NumericAnswer from '@site/src/components/NumericAnswer';
import Parsons from '@site/src/components/Parsons';
import WaveDraw from '@site/src/components/WaveDraw';
import Sources from '@site/src/components/Sources';

export default {
  ...MDXComponents,
  CourseMeta,
  ModuleList,
  ToolStamp,
  CounterPlayground,
  RfInstrument,
  Quiz,
  NumericAnswer,
  Parsons,
  WaveDraw,
  Sources,
};
