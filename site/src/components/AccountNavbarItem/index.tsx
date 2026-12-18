// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
// Navbar entry for accounts: "Sign in" when signed out, the learner's avatar and name when
// signed in. Both open /account. Renders nothing when accounts are off.
import React from 'react';
import Link from '@docusaurus/Link';
import clsx from 'clsx';
import {useAccount} from '@site/src/lib/account';
import styles from './styles.module.css';

type Props = {mobile?: boolean; className?: string};

export default function AccountNavbarItem({mobile, className}: Props): React.ReactElement | null {
  const account = useAccount();
  if (account.status === 'off') return null;
  const signedIn = account.status === 'signed-in';
  const name = signedIn ? account.profile?.display_name || account.profile?.github_login || 'Your profile' : null;
  const avatar = signedIn ? account.profile?.avatar_url : null;
  const label = signedIn ? name : 'Sign in';

  if (mobile) {
    return (
      <li className="menu__list-item">
        <Link className={clsx('menu__link', className)} to="/account">
          {signedIn ? `Profile: ${name}` : 'Sign in'}
        </Link>
      </li>
    );
  }
  return (
    <Link
      to="/account"
      className={clsx('navbar__item', styles.item, !signedIn && styles.signIn, account.status === 'loading' && styles.loading, className)}
      aria-label={signedIn ? `Your profile (${name})` : 'Sign in to save your progress'}>
      {avatar ? <img className={styles.avatar} src={avatar} alt="" width={24} height={24} /> : null}
      <span className={styles.label}>{account.status === 'loading' ? 'Sign in' : label}</span>
    </Link>
  );
}
