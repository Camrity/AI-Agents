import { expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import QuestionBank from './QuestionBank'
import { questionBankFilters, searchQuestionBank } from '../api/client'

vi.mock('../api/client', () => ({ questionBankFilters: vi.fn(), searchQuestionBank: vi.fn() }))

it('recovers from a stale page while keeping the selected company', async () => {
  questionBankFilters.mockResolvedValue({
    companies: ['google'],
    company_counts: { google: 1 },
    periods: ['all'],
    questions: 1,
  })
  searchQuestionBank.mockImplementation(async ({ offset }) => ({
    total: 1,
    items: offset
      ? []
      : [
          {
            company: 'google',
            period: 'all',
            id: 1,
            title: 'Two Sum',
            difficulty: 'Easy',
            frequency: 100,
            acceptance: 50,
            url: 'https://leetcode.com/problems/two-sum/',
          },
        ],
  }))
  render(
    <MemoryRouter initialEntries={['/question-bank?company=google&offset=60']}>
      <QuestionBank />
    </MemoryRouter>,
  )
  expect(await screen.findByText('This page is beyond the last matching question.')).toBeVisible()
  await userEvent.setup().click(screen.getByRole('button', { name: 'Return to first page' }))
  expect(await screen.findByRole('link', { name: /Two Sum/ })).toBeVisible()
  expect(searchQuestionBank).toHaveBeenLastCalledWith(
    expect.objectContaining({ company: 'google', offset: 0 }),
    expect.any(AbortSignal),
  )
})
