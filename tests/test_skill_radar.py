from itertools import combinations
from random import Random

from skills.camrity.scripts.radar import analyze


def test_recommendation_matches_exhaustive_search():
    rng = Random(83)
    vocabulary = ["docker", "git", "python", "rust", "sql"]
    for _ in range(60):
        jobs = [
            {"job_id": i, "skill_gaps": rng.sample(vocabulary, rng.randrange(5))}
            for i in range(15)
        ]
        for budget in (1, 2):
            candidates = [
                c for n in range(budget + 1) for c in combinations(vocabulary, n)
            ]

            def score(path):
                return sum(
                    bool(j["skill_gaps"]) and set(j["skill_gaps"]) <= set(path)
                    for j in jobs
                )

            best = min(candidates, key=lambda path: (-score(path), len(path), path))
            result = analyze(jobs, budget)["best"]
            assert result["skills"] == list(best)
            assert result["additional_roles"] == score(best)


def test_scenario_distinguishes_missing_and_empty_evidence():
    jobs = [
        {"job_id": 1, "skill_gaps": None},
        {"job_id": 2, "skill_gaps": []},
        {"job_id": 3, "skill_gaps": [" SQL ", "sql", "Python"]},
    ]
    result = analyze(jobs, 1, ["SQL", "python"])
    assert result["already_clear"] == result["missing_evidence"] == 1
    assert result["best"]["additional_roles"] == 0
    assert [row["job_id"] for row in result["what_if"]["roles"]] == [3]
