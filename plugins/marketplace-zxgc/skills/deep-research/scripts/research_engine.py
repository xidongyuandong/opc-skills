#!/usr/bin/env python3
"""
Deep Research Engine — STATE SCAFFOLD (not a runtime orchestrator)

This file provides phase instruction templates and research state persistence.
It does NOT drive Claude Code — Claude is the orchestrator; this file provides
data structures and CLI utilities for state management.

For the actual research workflow, see reference/methodology.md.
For the evidence substrate, see scripts/citation_manager.py and scripts/evidence_store.py.
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum


class ResearchPhase(Enum):
    """Research pipeline phases"""
    SCOPE = "scope"
    PLAN = "plan"
    RETRIEVE = "retrieve"
    TRIANGULATE = "triangulate"
    SYNTHESIZE = "synthesize"
    CRITIQUE = "critique"
    REFINE = "refine"
    PACKAGE = "package"


class ResearchMode(Enum):
    """Research depth modes"""
    QUICK = "quick"  # 3 phases: scope, retrieve, package
    STANDARD = "standard"  # 6 phases: skip refine and critique
    DEEP = "deep"  # Full 8 phases
    ULTRADEEP = "ultradeep"  # 8 phases + extended iterations


@dataclass
class Source:
    """Represents a research source"""
    url: str
    title: str
    snippet: str
    retrieved_at: str
    credibility_score: float = 0.0
    source_type: str = "web"  # web, academic, documentation, code
    verification_status: str = "unverified"  # unverified, verified, conflicted

    def to_citation(self, index: int) -> str:
        """Generate citation string"""
        return f"[{index}] {self.title} - {self.url} (Retrieved: {self.retrieved_at})"


@dataclass
class ResearchState:
    """Maintains research state across phases"""
    query: str
    mode: ResearchMode
    phase: ResearchPhase
    scope: Dict[str, Any]
    plan: Dict[str, Any]
    sources: List[Source]
    findings: List[Dict[str, Any]]
    synthesis: Dict[str, Any]
    critique: Dict[str, Any]
    report: str
    metadata: Dict[str, Any]

    def save(self, filepath: Path):
        """Save research state to file with retry logic"""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                with open(filepath, 'w') as f:
                    json.dump(self._serialize(), f, indent=2)
                return  # Success
            except (IOError, OSError) as e:
                if attempt == max_retries - 1:
                    # Final attempt failed
                    raise IOError(f"Failed to save state after {max_retries} attempts: {e}")
                # Wait with exponential backoff before retry
                wait_time = (attempt + 1) * 0.5  # 0.5s, 1s, 1.5s
                time.sleep(wait_time)

    def _serialize(self) -> dict:
        """Convert to serializable dict"""
        return {
            'query': self.query,
            'mode': self.mode.value,
            'phase': self.phase.value,
            'scope': self.scope,
            'plan': self.plan,
            'sources': [asdict(s) for s in self.sources],
            'findings': self.findings,
            'synthesis': self.synthesis,
            'critique': self.critique,
            'report': self.report,
            'metadata': self.metadata
        }

    @classmethod
    def load(cls, filepath: Path) -> 'ResearchState':
        """Load research state from file"""
        with open(filepath, 'r') as f:
            data = json.load(f)

        return cls(
            query=data['query'],
            mode=ResearchMode(data['mode']),
            phase=ResearchPhase(data['phase']),
            scope=data['scope'],
            plan=data['plan'],
            sources=[Source(**s) for s in data['sources']],
            findings=data['findings'],
            synthesis=data['synthesis'],
            critique=data['critique'],
            report=data['report'],
            metadata=data['metadata']
        )


class ResearchEngine:
    """Main research orchestration engine"""

    def __init__(self, mode: ResearchMode = ResearchMode.STANDARD, output_dir: Optional[Path] = None):
        self.mode = mode
        self.state: Optional[ResearchState] = None
        self.output_dir = Path(output_dir) if output_dir is not None else Path.home() / ".claude" / "research_output"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def initialize_research(self, query: str) -> ResearchState:
        """Initialize new research session"""
        self.state = ResearchState(
            query=query,
            mode=self.mode,
            phase=ResearchPhase.SCOPE,
            scope={},
            plan={},
            sources=[],
            findings=[],
            synthesis={},
            critique={},
            report="",
            metadata={
                'started_at': datetime.now().isoformat(),
                'version': '1.0'
            }
        )
        return self.state

    def get_phase_instructions(self, phase: ResearchPhase) -> str:
        """Display concise phase pointers; references own the research protocol."""
        instructions = {
            ResearchPhase.SCOPE: (
                "Freeze the central question, reader decision, scope, cutoff and profile "
                "in templates/research_brief.md; build the question tree."),
            ResearchPhase.PLAN: (
                "Freeze the plan version, source policy, execution authorization, "
                "deliverables and quality gates. Human review confirms this plan once."),
            ResearchPhase.RETRIEVE: (
                "Use supplied material first, then quality-gap-driven retrieval. "
                "For scholarly work retain newest-first discovery and authority identity. "
                "Persist sources and source-located evidence; counts are not completion."),
            ResearchPhase.TRIANGULATE: (
                "Review evidence, independence, contradictions and numeric comparability. "
                "Register claims and run strict support checks. Lexical overlap is not "
                "entailment; supported claims need current hash-bound semantic review."),
            ResearchPhase.SYNTHESIZE: (
                "Refine one outline against coverage. Explain mechanisms, compare aligned "
                "metrics and join section conclusions into one answer; do not concatenate "
                "independent drafts."),
            ResearchPhase.CRITIQUE: (
                "Review the central answer, omissions, sources, counterevidence, numeric "
                "denominators and reader usefulness. Structural lint is not semantic review."),
            ResearchPhase.REFINE: (
                "Repair named gaps automatically through plan-authorized routes. Renew reviews "
                "after relevant changes. Exhausted routes with unresolved gaps mean partial."),
            ResearchPhase.PACKAGE: (
                "Read reference/report-assembly.md and reference/quality-gates.md. "
                "Write the body and synthesis before the summary, then place summary first. "
                "Use profile-appropriate headings and keep audit logs in sidecars. "
                "A real nonempty report plus evidence and current semantic review is required "
                "for verified delivery; this scaffold does not produce those artifacts."),
        }
        return ("# Phase: " + phase.value.upper() + "\n\n" +
                instructions.get(phase, "No instructions available for this phase") +
                "\n\nRead reference/methodology.md for the full protocol. "
                "This output only displays instructions, not execution evidence.\n")

    def execute_phase(self, phase: ResearchPhase) -> Dict[str, Any]:
        """Execute a research phase"""
        print(f"\n{'='*80}")
        print(f"PHASE {phase.value.upper()}: Starting...")
        print(f"{'='*80}\n")

        instructions = self.get_phase_instructions(phase)
        print(instructions)

        # In real usage, Claude will execute these instructions
        # This returns a structured result that Claude should populate
        result = {
            'phase': phase.value,
            'status': 'instructions_displayed',
            'timestamp': datetime.now().isoformat()
        }

        return result

    def run_pipeline(self, query: str) -> Optional[str]:
        """Display phase instructions and persist scaffold state, not research."""
        print(f"\n{'#'*80}")
        print(f"# DEEP RESEARCH ENGINE")
        print(f"# Query: {query}")
        print(f"# Mode: {self.mode.value}")
        print(f"{'#'*80}\n")

        # Initialize research
        if self.state is None:
            self.initialize_research(query)
        elif self.state.query != query:
            raise ValueError('Resume query differs from saved state')
        self.state.metadata['execution_status'] = 'instructions_displayed'
        self.state.metadata['phase_results'] = []
        state_file = self.output_dir / f"research_state_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"

        # Determine phases based on mode
        phases = self._get_phases_for_mode()

        # Execute each phase
        for phase in phases:
            self.state.phase = phase
            result = self.execute_phase(phase)
            self.state.metadata['phase_results'].append(result)

            # Save state after each phase
            self.state.save(state_file)
            print(f"\nPhase {phase.value}: {result['status']}. State saved to: {state_file}\n")

        # Generate report path
        print(f"\n{'='*80}")
        print('SCAFFOLD INSTRUCTIONS DISPLAYED — research has not been executed')
        print(f'State artifact: {state_file}')
        print('No report artifact generated; research and semantic review remain pending.')
        print(f"{'='*80}\n")

        return None

    def _get_phases_for_mode(self) -> List[ResearchPhase]:
        """Get phases based on research mode"""
        if self.mode == ResearchMode.QUICK:
            return [
                ResearchPhase.SCOPE,
                ResearchPhase.RETRIEVE,
                ResearchPhase.PACKAGE
            ]
        elif self.mode == ResearchMode.STANDARD:
            return [
                ResearchPhase.SCOPE,
                ResearchPhase.PLAN,
                ResearchPhase.RETRIEVE,
                ResearchPhase.TRIANGULATE,
                ResearchPhase.SYNTHESIZE,
                ResearchPhase.PACKAGE
            ]
        elif self.mode == ResearchMode.DEEP:
            return list(ResearchPhase)
        elif self.mode == ResearchMode.ULTRADEEP:
            # In ultradeep, we might iterate some phases
            return list(ResearchPhase)

        return list(ResearchPhase)


def main():
    """CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Deep Research Engine for Claude Code",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python research_engine.py --query "state of quantum computing 2025" --mode deep
  python research_engine.py --query "PostgreSQL vs Supabase comparison" --mode standard
  python research_engine.py -q "longevity biotech funding trends" -m ultradeep
        """
    )

    parser.add_argument(
        '--query', '-q',
        type=str,
        required=True,
        help='Research question or topic'
    )

    parser.add_argument(
        '--mode', '-m',
        type=str,
        choices=['quick', 'standard', 'deep', 'ultradeep'],
        default='standard',
        help='Research depth mode (default: standard)'
    )

    parser.add_argument(
        '--resume',
        type=str,
        help='Resume from saved state file'
    )
    parser.add_argument('--output-dir', type=Path, help='Directory for scaffold state artifacts')

    args = parser.parse_args()

    # Initialize engine
    mode = ResearchMode(args.mode)
    engine = ResearchEngine(mode=mode, output_dir=args.output_dir)

    if args.resume:
        # Load previous state
        state_file = Path(args.resume)
        if not state_file.exists():
            print(f"Error: State file not found: {state_file}", file=sys.stderr)
            sys.exit(1)
        engine.state = ResearchState.load(state_file)
        engine.mode = engine.state.mode
        print(f"Resumed research from: {state_file}")

    # Run pipeline
    engine.run_pipeline(args.query)
    print('\nAn agent must execute the displayed instructions and validate real report artifacts.')


if __name__ == '__main__':
    main()
