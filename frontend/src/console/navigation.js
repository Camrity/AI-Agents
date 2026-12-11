export const sections = [
  {
    label: 'Workspace',
    items: [
      ['Overview', '/', 'grid', 'Workspace overview'],
      ['Profile', '/profile', 'user', 'Identity, résumé and matching preferences'],
      ['Integrations', '/integrations', 'link', 'Google permissions and coding accounts'],
    ],
  },
  {
    label: 'Job search',
    items: [
      ['Weekly Plan', '/weekly-plan', 'calendar', 'Review, swap and confirm ranked matches'],
      ['Applications', '/applications', 'stack', 'Application status and next actions'],
      ['Resumes', '/resumes', 'file', 'Preview and download tailored PDFs'],
      ['Reports', '/reports', 'chart', 'Weekly outcomes and learning priorities'],
    ],
  },
  {
    label: 'Preparation',
    items: [
      ['Company questions', '/question-bank', 'code', 'Filter interview questions by company, time window and difficulty'],
      ['Study Desk', '/study', 'book', 'Coding accounts, solved questions, activity heatmap and topic notes'],
      ['Prep Guide', '/prep-guide', 'target', 'Role-specific guides and mock interviews'],
    ],
  },
  {
    label: 'Automation',
    items: [
      ['Agent controls', '/workspace', 'flow', 'Mail monitoring, reply rules and sheet sync'],
      ['Recruiting inbox', '/inbox', 'mail', 'Review notifications and approve replies'],
    ],
  },
  {
    label: 'Hiring',
    items: [['Hiring shortlist', '/shortlist', 'stack', 'Rank candidate skills from a CSV']],
  },
]
export const destinations = sections.flatMap((section) => section.items)
