// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Adds the account item (Sign in / your profile) to the navbar's item types.
import ComponentTypes from '@theme-original/NavbarItem/ComponentTypes';
import AccountNavbarItem from '@site/src/components/AccountNavbarItem';

export default {
  ...ComponentTypes,
  'custom-account': AccountNavbarItem,
};
