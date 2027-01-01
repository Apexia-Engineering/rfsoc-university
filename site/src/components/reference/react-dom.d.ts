// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// The one react-dom function the limits page uses. The package ships no types of its own.
declare module 'react-dom' {
  export function flushSync<R>(fn: () => R): R;
}
