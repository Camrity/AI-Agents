import { describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import StudyPage from './StudyPage.jsx'
import { AccountContext } from '../utils/account.js'
import * as api from '../api/client.js'

vi.mock('../api/client.js', () => ({
  readDesk: vi.fn(),
  loadVideos: vi.fn(),
  saveNote: vi.fn(),
  syncHandle: vi.fn(),
  googleStart: (feature) => '/auth/google/start?feature=' + feature,
}))

describe('Study Desk', () => {
  it('keeps an edit attached to its topic and exposes separate Google grants', async () => {
    const notes = {}
    api.readDesk.mockImplementation(async (_, topic) => ({
      connections: [
        {
          platform: 'leetcode',
          name: 'LeetCode',
          coverage: 'Recent accepted submissions',
          solved: [],
          count: 0,
        },
      ],
      questions: [
        {
          key: 'two-sum',
          title: 'Two Sum',
          platform: 'leetcode',
          url: 'https://leetcode.com/problems/two-sum/',
        },
      ],
      topics: { arrays: 'Arrays and hashing', graphs: 'Graph traversal' },
      note: notes[topic] || '',
    }))
    api.loadVideos.mockResolvedValue({ source: "Editor's pick", items: [] })
    api.saveNote.mockImplementation(async (_, topic, text) => {
      notes[topic] = text
    })
    render(
      <MemoryRouter>
        <AccountContext.Provider
          value={{
            user: { id: 7, email: 'alex@example.com' },
            grants: { files: false, mail: false },
          }}
        >
          <StudyPage />
        </AccountContext.Provider>
      </MemoryRouter>,
    )
    const user = userEvent.setup()
    const note = await screen.findByLabelText('Topic notebook')
    expect(screen.getByRole('link', { name: 'Connect Drive and Sheets' })).toHaveAttribute(
      'href',
      '/auth/google/start?feature=files',
    )
    await user.type(note, 'Track repeated values')
    expect(screen.getByRole('button', { name: 'Graph traversal' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Save note' }))
    expect(await screen.findByText('Note saved.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Graph traversal' }))
    expect(await screen.findByLabelText('Topic notebook')).toHaveValue('')
    await user.click(screen.getByRole('button', { name: 'Arrays and hashing' }))
    expect(await screen.findByLabelText('Topic notebook')).toHaveValue('Track repeated values')
    const card = screen.getByRole('heading', { name: 'LeetCode' }).closest('article')
    await user.type(within(card).getByLabelText('Public handle'), 'alex')
    await user.click(within(card).getByRole('button', { name: 'Import solves' }))
    expect(api.syncHandle).toHaveBeenCalledWith(7, 'leetcode', 'alex')
  })
})

it('filters dated solves across judges and keeps legacy imports searchable', async () => {
  const first = Date.UTC(2024, 1, 29, 8) / 1000
  const solve = (key, solved_at) => ({
    key,
    title: key,
    solved_at,
    url: 'https://example.com/' + key,
  })
  api.readDesk.mockResolvedValue({
    connections: [
      {
        name: 'LeetCode',
        platform: 'leetcode',
        handle: 'a',
        count: 2,
        solved: [solve('Merge', first), solve('Legacy', null)],
      },
      {
        name: 'AtCoder',
        platform: 'atcoder',
        handle: 'b',
        count: 1,
        solved: [solve('Frog', first)],
      },
    ],
    topics: {},
    questions: [],
    note: '',
  })
  api.loadVideos.mockResolvedValue({ items: [] })
  render(
    <MemoryRouter>
      <AccountContext.Provider value={{ user: { id: 7 }, grants: {} }}>
        <StudyPage />
      </AccountContext.Provider>
    </MemoryRouter>,
  )
  const user = userEvent.setup()
  await user.selectOptions(await screen.findByLabelText('Calendar year'), '2024')
  await user.click(screen.getByRole('button', { name: /2 problems$/ }))
  expect(screen.queryByRole('link', { name: /Legacy/ })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Frog/ })).toBeInTheDocument()
  await user.selectOptions(screen.getByLabelText('Activity platform'), 'leetcode')
  expect(screen.queryByRole('link', { name: /Frog/ })).not.toBeInTheDocument()
  await user.type(screen.getByLabelText('Search solved questions'), 'leg')
  expect(screen.getByText('Date unavailable')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Legacy/ })).toBeInTheDocument()
})
