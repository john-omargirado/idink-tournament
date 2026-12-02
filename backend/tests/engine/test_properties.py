from random import Random

from backend.app.engine import (
    Entry,
    GameScore,
    MatchResult,
    calculate_standings,
    draw_pools,
    generate_bracket,
    generate_round_robin,
)


def test_seeded_draw_properties_for_supported_entry_and_pool_counts() -> None:
    for entry_count in range(6, 17):
        for pool_count in range(2, min(4, entry_count) + 1):
            entry_ids = tuple(range(1, entry_count + 1))
            draw = draw_pools(entry_ids, pool_count, seed=entry_count * 100 + pool_count)
            pool_sizes = [
                sum(step.pool_index == index for step in draw.steps)
                for index in range(pool_count)
            ]

            assert sorted(step.entry_id for step in draw.steps) == list(entry_ids)
            assert max(pool_sizes) - min(pool_sizes) <= 1


def test_seeded_bracket_properties_for_two_to_sixteen_entries() -> None:
    for entry_count in range(2, 17):
        matches = generate_bracket(tuple(range(1, entry_count + 1)))
        first_round = [match for match in matches if match.round_number == 1]
        scheduled_entry_ids = [
            entry_id
            for match in first_round
            for entry_id in (match.entry_a_id, match.entry_b_id)
            if entry_id is not None
        ]

        assert sorted(scheduled_entry_ids) == list(range(1, entry_count + 1))
        assert all(
            match.entry_a_id is None
            or match.entry_b_id is None
            or match.entry_a_id != match.entry_b_id
            for match in matches
        )
        for match in matches:
            for source_id in (match.source_a_match_id, match.source_b_match_id):
                if source_id is not None:
                    source = next(item for item in matches if item.id == source_id)
                    assert source.round_number < match.round_number


def test_seeded_random_round_robin_results_always_rank_every_entry_once() -> None:
    rng = Random(93482)
    for entry_count in range(2, 10):
        entry_ids = tuple(range(1, entry_count + 1))
        results = []
        for match_id, (entry_a_id, entry_b_id) in enumerate(
            generate_round_robin(entry_ids),
            start=1,
        ):
            winner_score = rng.randint(11, 21)
            loser_score = rng.randint(0, winner_score - 2)
            if rng.randrange(2):
                scores = (GameScore(winner_score, loser_score),)
            else:
                scores = (GameScore(loser_score, winner_score),)
            results.append(
                MatchResult(match_id, entry_a_id, entry_b_id, scores)
            )

        standings = calculate_standings(
            tuple(Entry(entry_id, rng.random()) for entry_id in entry_ids),
            results,
        )

        assert sorted(row.entry_id for row in standings) == list(entry_ids)
        assert sum(row.wins for row in standings) == len(results)
        assert sum(row.losses for row in standings) == len(results)
