"""Exact one- and two-skill scenarios over a snapshot of scored jobs."""

from collections import Counter


def analyze(jobs, budget=2, assumed=()):
    if budget not in (1, 2):
        raise ValueError("Skill budget must be 1 or 2.")
    if not isinstance(jobs, list):
        raise ValueError("Expected a jobs array.")

    seen = set()
    gaps_by_job = []
    counts = Counter()
    skipped = 0
    for job in jobs:
        if not isinstance(job, dict) or type(job.get("job_id")) is not int:
            raise ValueError("Each job needs an integer job_id.")
        job_id = job["job_id"]
        if job_id in seen:
            raise ValueError(f"Duplicate job_id {job_id}.")
        seen.add(job_id)
        gaps = job.get("skill_gaps")
        if not isinstance(gaps, list) or not all(
            isinstance(s, str) and s.strip() for s in gaps
        ):
            skipped += 1
            continue
        required = frozenset(s.strip().casefold() for s in gaps)
        counts[required] += 1
        gaps_by_job.append((job, required))

    singles = {next(iter(g)): n for g, n in counts.items() if len(g) == 1}
    candidates = {(s,) for s in singles}
    if budget == 2:
        candidates.update(tuple(sorted(g)) for g in counts if len(g) == 2)
        # A pair never seen together can only cover its two singleton groups.
        strongest = sorted(singles, key=lambda s: (-singles[s], s))[:2]
        if len(strongest) == 2:
            candidates.add(tuple(sorted(strongest)))

    def gain(skills):
        total = sum(singles.get(s, 0) for s in skills)
        if len(skills) == 2:
            total += counts[frozenset(skills)]
        return total

    def scenario(skills):
        learned = set(skills)
        covered = [
            {key: job.get(key) for key in ("job_id", "company_name", "role_title")}
            for job, gaps in gaps_by_job
            if gaps and gaps <= learned
        ]
        return {
            "skills": sorted(learned),
            "additional_roles": len(covered),
            "roles": covered,
        }

    best = min(candidates, key=lambda c: (-gain(c), len(c), c), default=())
    result = {
        "jobs_seen": len(jobs),
        "missing_evidence": skipped,
        "already_clear": counts[frozenset()],
        "budget": budget,
        "best": scenario(best),
    }
    if assumed:
        result["what_if"] = scenario(s.strip().casefold() for s in assumed if s.strip())
    return result
