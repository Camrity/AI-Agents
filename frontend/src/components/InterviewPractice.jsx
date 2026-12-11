import { useState } from 'react'
import { getPractice, ratePractice, startPractice } from '../api/client.js'

export default function InterviewPractice({ applicationId }) {
  const [round, setRound] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  async function update(request) {
    setBusy(true)
    setError(null)
    try {
      setRound(await request())
    } catch (err) {
      setError(err.message || 'Could not save your practice. Open your saved round to continue.')
    } finally {
      setBusy(false)
    }
  }

  async function openRound() {
    // Codex can advance the same round while this page is closed. Resume from the API cursor.
    const saved = await getPractice(applicationId)
    return saved ?? startPractice(applicationId, 1)
  }

  function rate(rating) {
    update(() => ratePractice(applicationId, round.round_number, round.next_position, rating))
  }

  const current = round?.questions.find((q) => q.position === round.next_position)
  return (
    <section className="prep-section" aria-label="Interview rehearsal" aria-busy={busy}>
      <h2 className="prep-section__title">Interview rehearsal</h2>
      {!round && (
        <button className="btn btn--primary" disabled={busy} onClick={() => update(openRound)}>
          Open practice round
        </button>
      )}
      {round && (
        <div className="prep-section__stack" aria-live="polite">
          {current ? (
            <>
              <p>Round {round.round_number} · Question {current.position} of {round.questions.length}</p>
              <h3>{current.question}</h3>
              <p>{current.follow_up}</p>
              <p>Answer aloud, then rate your recall.</p>
              <div className="flex flex-wrap gap-2">
                <button className="btn btn--secondary" disabled={busy} onClick={() => rate('revisit')}>Practice again</button>
                <button className="btn btn--primary" disabled={busy} onClick={() => rate('confident')}>Felt confident</button>
              </div>
            </>
          ) : (
            <>
              <h3>Round {round.round_number} complete</h3>
              <ul>
                {round.questions.map((q) => (
                  <li key={q.position}>{q.question} — {q.rating === 'confident' ? 'Confident' : 'Practice again'}</li>
                ))}
              </ul>
              <button className="btn btn--primary" disabled={busy}
                onClick={() => update(() => startPractice(applicationId, round.round_number + 1))}>
                Start next round
              </button>
            </>
          )}
        </div>
      )}
      {error && (
        <div role="alert">
          <p>{error}</p>
          {round && <button className="btn btn--secondary" disabled={busy} onClick={() => update(openRound)}>Reload saved round</button>}
        </div>
      )}
    </section>
  )
}
