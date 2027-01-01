import React from 'react';
import ComponentCreator from '@docusaurus/ComponentCreator';

export default [
  {
    path: '/account',
    component: ComponentCreator('/account', '912'),
    exact: true
  },
  {
    path: '/capstone',
    component: ComponentCreator('/capstone', '350'),
    exact: true
  },
  {
    path: '/glossary',
    component: ComponentCreator('/glossary', 'bed'),
    exact: true
  },
  {
    path: '/interview',
    component: ComponentCreator('/interview', '754'),
    exact: true
  },
  {
    path: '/judging-results',
    component: ComponentCreator('/judging-results', 'e2e'),
    exact: true
  },
  {
    path: '/limits',
    component: ComponentCreator('/limits', '90f'),
    exact: true
  },
  {
    path: '/privacy',
    component: ComponentCreator('/privacy', '476'),
    exact: true
  },
  {
    path: '/rfsoc-book',
    component: ComponentCreator('/rfsoc-book', '7fa'),
    exact: true
  },
  {
    path: '/what-matters',
    component: ComponentCreator('/what-matters', 'fae'),
    exact: true
  },
  {
    path: '/without-a-board',
    component: ComponentCreator('/without-a-board', 'a5a'),
    exact: true
  },
  {
    path: '/courses',
    component: ComponentCreator('/courses', 'c8d'),
    routes: [
      {
        path: '/courses',
        component: ComponentCreator('/courses', 'f72'),
        routes: [
          {
            path: '/courses',
            component: ComponentCreator('/courses', 'd68'),
            routes: [
              {
                path: '/courses/hello',
                component: ComponentCreator('/courses/hello', 'b56'),
                exact: true,
                sidebar: "defaultSidebar"
              }
            ]
          }
        ]
      }
    ]
  },
  {
    path: '/',
    component: ComponentCreator('/', 'e5f'),
    exact: true
  },
  {
    path: '*',
    component: ComponentCreator('*'),
  },
];
