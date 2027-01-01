// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The explorers, by name. Each one is loaded only on the pages that use it; the server still
// renders it in full, so the page reads the same before the script arrives. See README.md here.
import React, {Suspense, lazy} from 'react';
import {styles} from './ui';

type Load<P> = () => Promise<{default: React.ComponentType<P>}>;
function explorer<P extends object>(load: Load<P>): (props: P) => React.ReactElement {
  const Part = lazy(load) as unknown as React.ComponentType<P>;
  return (props: P) => (
    <Suspense fallback={<div className={styles.frame} style={{minHeight: '36rem'}} />}>
      <Part {...props} />
    </Suspense>
  );
}

export const AliasExplorer = explorer(() => import('./AliasExplorer'));
export const WindowExplorer = explorer(() => import('./WindowExplorer'));
export const QuantizeExplorer = explorer(() => import('./QuantizeExplorer'));
export const FirExplorer = explorer(() => import('./FirExplorer'));
export const CicExplorer = explorer(() => import('./CicExplorer'));
export const JitterExplorer = explorer(() => import('./JitterExplorer'));
export const GainChainExplorer = explorer(() => import('./GainChainExplorer'));
export const SlackExplorer = explorer(() => import('./SlackExplorer'));
export const MtbfExplorer = explorer(() => import('./MtbfExplorer'));
export const FifoExplorer = explorer(() => import('./FifoExplorer'));
export const AxisExplorer = explorer(() => import('./AxisExplorer'));
export const ThroughputExplorer = explorer(() => import('./ThroughputExplorer'));
export const ChannelizerExplorer = explorer(() => import('./ChannelizerExplorer'));
export const FloorExplorer = explorer(() => import('./FloorExplorer'));
