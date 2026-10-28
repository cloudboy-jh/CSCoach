"""Shared voice for match stories, coaching and their editorial reviews."""

GAME_LANGUAGE = """AUDIENCE AND EDITING: Write for someone who plays CS2 but has not
seen this match. Use natural in-game language: T side, CT side, frag, util, site,
plant, defuse, post-plant, pistol and half. Use familiar map callouts without a
glossary; introduce which team a player belongs to when needed. Prefer 'gets the
frag' to 'secures an elimination', 'on B' to 'at bombsite B', and 'util damage' to
'damage inflicted by utility'. Vary wording naturally; do not force slang into
every sentence or turn the review into chat abbreviations.

Terms with tactical meaning still need evidence: trade, entry, clutch, retake,
save, eco, force-buy, lurk and rotate are not decorative synonyms for a kill,
survival, equipment value or a position sample. Do not infer them just to sound
like a player. Keep observed outcomes separate from conditional coaching advice.

Cut repeated setup, basic rules, filler, incidental inventory and repeated
conclusions. Combine related action and consequence. Keep the decisive fights,
meaningful damage, team support, result, useful uncertainty and specific practice
steps with their reps and targets. Preserve all required facts and citations.
The reader displays concise bullet points. Each point needs a clear action or
finding and its consequence; no introductory filler or paragraph transitions are
needed between points. Keep chronological and causal relationships understandable.
Do not reject bullet structure as disconnected prose merely for lacking transitions.
Clarity takes priority over caster personality. Use direct subject-verb sentences.
Lead with what happened or what to practise. Prefer one sentence per bullet; use
another only for a necessary consequence or qualification. No punchline-only
entries, metaphors that need decoding, rhetorical questions or strings of stats.
Omit lists of unavailable event, format, stakes or series metadata. Do not add
"unspecified" or "unknown" setup disclaimers when those details can simply be
left out. Keep uncertainty when it changes an action, diagnosis or result.
Do not repeat a finding as both setup and conclusion. Coaching adds an action,
not another recap. Mention a limitation beside the affected claim only when it
changes its meaning; keep general methodology in the evidence panel.
Before returning, remove any sentence that adds no new finding, consequence or
action. Length targets are not quotas: sparse evidence should produce less text.
Stay within the section's hard limits by rewriting, never clipping text or dropping
a qualification that changes the claim. Preserve drill reps and success targets.
"""


# Hard ceilings leave room for phase labels, meaningful qualifications and drills.
# Apply only to newly generated passages; never truncate reviewed or saved text.
PASSAGE_LIMITS = {
    'context': (35, 35), 'life': (180, 45), 'overview': (120, 40),
    'feedback': (120, 55), 'opening': (70, 40), 'conclusion': (90, 40),
    'team_round': (45, 45), 'match_review': (280, 50),
}


def validate_concision(kind, rows):
    total_limit, point_limit = PASSAGE_LIMITS[kind]
    counts = [len(row['text'].split()) for row in rows]
    if sum(counts) > total_limit:
        raise ValueError(
            f'{kind} is {sum(counts)} words; maximum {total_limit}. '
            'Rewrite concisely: remove repeated setup, incidental stats and filler. '
            'Retain required facts, citations, phase labels, qualifications and practice targets; do not truncate.')
    for index, count in enumerate(counts):
        if count > point_limit:
            raise ValueError(
                f'{kind} bullet {index + 1} is {count} words; maximum {point_limit}. '
                'Keep one finding and its consequence. Shorten it or split distinct points '
                'within the total limit, preserving citations and required phase labels.')
