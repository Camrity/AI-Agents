import { expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import WorkspacePage from './WorkspacePage.jsx'
import { approveReply, getMailUpdates, getWorkspace, requestSheetSync, saveWorkspace } from '../api/client.js'

vi.mock('../api/client.js', () => ({
  approveReply: vi.fn(), getMailUpdates: vi.fn(), getWorkspace: vi.fn(),
  requestSheetSync: vi.fn(), saveWorkspace: vi.fn(), markUpdateRead: vi.fn(),
}))

it('names the agent, requests a workbook refresh and approves the exact reply', async () => {
  localStorage.setItem('camrity_user_id', '9')
  const prefs = { paired: true, name: 'Scout', mail_enabled: true, ack_sender: '', spreadsheet_id: 'my_example_sheet',
    auto_sync: false, credentials_present: true }
  getWorkspace.mockResolvedValue(prefs)
  saveWorkspace.mockResolvedValue({ ...prefs, name: 'Rowan' })
  getMailUpdates.mockResolvedValue({unread: 1, items: [{id: 3, application_id: 7, company: 'Example', role: 'Engineer', subject: 'Interview tomorrow',
    received_at: 100, kind: 'interview', recipient: 'recruiter@example.org', reply_state: 'review', reply_text: 'Thanks.'}]})
  const user = userEvent.setup()
  render(<MemoryRouter><WorkspacePage /></MemoryRouter>)
  const name = await screen.findByLabelText('Agent name')
  await user.clear(name); await user.type(name, 'Rowan')
  await user.click(screen.getByText('Save settings'))
  expect(saveWorkspace).toHaveBeenCalledWith(9, expect.objectContaining({name:'Rowan'}))
  await user.click(screen.getByText('Sync now'))
  expect(requestSheetSync).toHaveBeenCalledWith(9)
  await user.click(screen.getByText('Review reply'))
  const reply = screen.getByLabelText('Reply to recruiter@example.org')
  await user.clear(reply); await user.type(reply, 'Tuesday works.')
  await user.click(screen.getByText('Approve and send'))
  expect(approveReply).toHaveBeenCalledWith(9, 3, 'Tuesday works.')
  expect(screen.getByText('Prepare for this role')).toHaveAttribute('href', '/prep-guide/7')
})
