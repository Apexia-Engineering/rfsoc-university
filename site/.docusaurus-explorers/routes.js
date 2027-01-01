import React from 'react';
import ComponentCreator from '@docusaurus/ComponentCreator';

export default [
  {
    path: '/courses',
    component: ComponentCreator('/courses', 'dc2'),
    routes: [
      {
        path: '/courses',
        component: ComponentCreator('/courses', '9ae'),
        routes: [
          {
            path: '/courses',
            component: ComponentCreator('/courses', 'c49'),
            routes: [
              {
                path: '/courses/aliasexplorer',
                component: ComponentCreator('/courses/aliasexplorer', 'bfa'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/axisexplorer',
                component: ComponentCreator('/courses/axisexplorer', '9bb'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/channelizerexplorer',
                component: ComponentCreator('/courses/channelizerexplorer', '210'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/cicexplorer',
                component: ComponentCreator('/courses/cicexplorer', '0f5'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/fifoexplorer',
                component: ComponentCreator('/courses/fifoexplorer', '148'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/firexplorer',
                component: ComponentCreator('/courses/firexplorer', '0ae'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/floorexplorer',
                component: ComponentCreator('/courses/floorexplorer', '6c7'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/gainchainexplorer',
                component: ComponentCreator('/courses/gainchainexplorer', '322'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/jitterexplorer',
                component: ComponentCreator('/courses/jitterexplorer', '109'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/mtbfexplorer',
                component: ComponentCreator('/courses/mtbfexplorer', 'bf7'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/quantizeexplorer',
                component: ComponentCreator('/courses/quantizeexplorer', '4ec'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/slackexplorer',
                component: ComponentCreator('/courses/slackexplorer', '808'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/throughputexplorer',
                component: ComponentCreator('/courses/throughputexplorer', '5df'),
                exact: true,
                sidebar: "defaultSidebar"
              },
              {
                path: '/courses/windowexplorer',
                component: ComponentCreator('/courses/windowexplorer', '6a8'),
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
    path: '*',
    component: ComponentCreator('*'),
  },
];
