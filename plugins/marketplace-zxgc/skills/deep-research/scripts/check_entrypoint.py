#!/usr/bin/env python3
"""Read-only verification of the canonical deep-research and compatibility route."""
import argparse
import json
import os
import re
from pathlib import Path


def check(entry, skills_root):
    try:
        entry = Path(entry).expanduser().resolve()
        canonical = (Path(skills_root).expanduser() / 'deep-research').resolve()
    except (OSError, RuntimeError) as exc:
        return {'status': 'fail', 'errors': ['path resolution failed: ' + str(exc)],
                'missing': [], 'boundary': 'filesystem routing only'}
    missing = [str(canonical / item) for item in (
        'SKILL.md', 'reference/methodology.md', 'reference/quality-gates.md',
        'reference/research-evidence-funnel.md',
        'reference/fixed-paper-transfer.md',
        'reference/historical-effect-evidence.md',
        'reference/codex-cli-parity.md',
        'scripts/research_capabilities.py',
        'reference/interact-evidence.md',
        'scripts/interact_evidence.py',
        'scripts/validate_effect_evidence.py',
        'scripts/verify_claim_support.py', 'scripts/validate_report.py',
        'templates/research_brief.md') if not (canonical / item).is_file()]
    errors = []
    if missing:
        errors.append('missing canonical files')
    if not entry.is_file():
        errors.append('missing entry file')
    elif entry != canonical / 'SKILL.md':
        body = entry.read_text(encoding='utf-8')
        markers = re.findall(r'<!-- deep-research-route: (.*?) -->', body)
        expected = {'version': 1, 'root_env': 'AGENTS_SKILLS_ROOT',
                    'default_root': '.agents/skills', 'skill': 'deep-research'}
        try:
            if len(markers) != 1 or json.loads(markers[0]) != expected:
                raise ValueError('missing or incompatible route declaration')
        except (ValueError, TypeError) as exc:
            errors.append('invalid compatibility route: ' + str(exc))
    if (canonical / 'SKILL.md').is_file():
        body = (canonical / 'SKILL.md').read_text(encoding='utf-8')
        if 'Compatibility Entry' in body:
            errors.append('canonical resolves to compatibility wrapper (routing loop)')
        for phrase in (
            'Research Evidence Funnel Contract',
            'historical-effect-evidence.md',
            'validate_effect_evidence.py',
            'canonical candidate count',
            'independent study-family',
            'Query and pagination coverage',
            'single final answer',
            'read-wechat-articles',
            'Cross-window research topic handoff',
            'research-topic-coverage.json',
            'A Markdown-only research report is `partial`',
            'Codex CLI Research Parity',
            'scripts/research_capabilities.py audit',
            'scripts/research_capabilities.py guard',
            'Dynamic public-page evidence with Interact',
            'scripts/interact_evidence.py plan',
            'scripts/interact_evidence.py verify',
            'eligible_for_review',
        ):
            # Prose may be line-wrapped without changing its contract.
            # This is not a normalization rule for code or source evidence.
            if ' '.join(phrase.split()) not in ' '.join(body.split()):
                errors.append('missing research evidence funnel phrase: ' + phrase)
    funnel = canonical / 'reference/research-evidence-funnel.md'
    if funnel.is_file():
        funnel_body = funnel.read_text(encoding='utf-8')
        for phrase in (
            'discovered', 'canonical_candidate', 'eligibility_reviewed',
            'body_available', 'scope_read', 'adoption_reviewed',
            'family_reviewed', 'complete`, `partial`, or `unknown',
            'evaluated object', 'current project',
        ):
            if phrase not in funnel_body:
                errors.append('missing funnel contract phrase: ' + phrase)
    return {'status': 'fail' if errors else 'pass', 'entry': str(entry),
            'canonical': str(canonical), 'missing': missing, 'errors': errors,
            'boundary': 'filesystem routing check, not runtime invocation proof'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entry', type=Path,
                        default=Path.home() / '.codex/skills/deep-research/SKILL.md')
    parser.add_argument('--skills-root', type=Path,
                        default=Path(os.environ.get('AGENTS_SKILLS_ROOT',
                                                    str(Path.home() / '.agents/skills'))))
    args = parser.parse_args()
    result = check(args.entry, args.skills_root)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
