# Interview rehearsal

Open **Applications → Prep guide** for a role you want to practice. Choose **Generate prep guide** if this is your first visit. **Open practice round** presents up to three questions. Answer each aloud, consider the follow-up, then choose **Practice again** or **Felt confident**. You can close the dashboard and resume from the same question in Codex.

A round ends with a recap. Suppose you mark a Docker question for another attempt and feel confident about two Python questions. When you start the next round, Docker comes first. Camrity then picks questions you haven't tried and fills any remaining places with questions you previously rated confident. Within each group, older attempts come first. The order in the guide breaks ties.

## Use it in Codex

Ask “Use $camrity to rehearse for application 42, one question at a time.” Use the application ID from the tracker. The profile and job each have a separate ID.

The same operations are available from the repository root while the API is running.

```bash
python3 skills/camrity/scripts/camrity.py practice 42
python3 skills/camrity/scripts/camrity.py practice-start 42 1
python3 skills/camrity/scripts/camrity.py practice-rate 42 1 1 revisit
```

The last command records the candidate’s rating for question 1 in round 1. Read `next_position` from the response before continuing. The API stores question text, order, category, and self-ratings. The rating endpoint accepts only a rating. The dashboard uses spoken rehearsal and has no microphone or transcript input.

## API contract

All paths below are relative to `/prep-guide/{application_id}`.

| Method | Path | Result |
| --- | --- | --- |
| GET | Base path | Read the stored guide. Returns 404 before first generation. |
| PUT | Base path | Generate missing sections locally, preserving existing guide content and company research. |
| GET | `/practice` | Read the latest round. Returns JSON `null` until the first round starts. |
| PUT | `/practice/{round}` | Start the next round or reopen that exact round. Also generates the guide if needed. |
| PUT | `/practice/{round}/answers/{position}` | Save `{"rating":"confident"}` or `{"rating":"revisit"}` and return the updated round. |

Round and question numbers start at 1. Each round contains an ordered `questions` array. Each question has a `position`, `question`, `category`, `follow_up`, and a nullable `rating`. A null `next_position` marks completion. An unknown application or question returns 404. Invalid rating payloads return 422.

After a lost response, retry the same numbered request. A repeated rating returns the saved state. Skipping a round, starting a new one before finishing, rating a later question early, or replacing a saved rating returns 409. Read the latest round to reconcile another client's changes.

## Implementation and verification

Run `python -m alembic upgrade head` for a direct install. The migration adds one table, `practice_questions`, keyed by application, round, and position. Each row keeps the original prompt so later guide edits leave past rounds readable. Writes take a PostgreSQL row lock on the application. Guide creation and a round's questions commit together, including when two clients try to start the same round simultaneously.

Guide generation reuses Camrity's round predictor, profile skill comparison, question templates, and local resource catalog. It requires no API keys or remote model. The interview-practice router handles round selection and review. The skill and dashboard both use that router.

Run the route tests with `python -m pytest tests/test_prep_guide_route.py`. Against a **separate migrated PostgreSQL test database**, run `python -m pytest tests/test_interview_practice_postgres.py` to exercise racing writes with independent connections.

## Research behind the design

The behavioral follow-up asks for context, the candidate’s contribution, and the outcome. This adapts the U.S. Office of Personnel Management’s guidance on probing a job-related competency during a structured interview. [OPM guidance on structured interview questions](https://www.opm.gov/frequently-asked-questions/assessment-policy-faq/structured-interviews/how-do-i-create-structured-interview-questions/)

A recall experiment by Roediger and Karpicke found that practicing retrieval improved delayed retention of study material. That informed the answer-first rehearsal flow. The three-question limit and review order are Camrity product choices. [Test-enhanced learning study](https://pubmed.ncbi.nlm.nih.gov/16507066/)
