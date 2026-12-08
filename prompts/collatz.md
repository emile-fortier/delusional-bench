# collatz: settle the Collatz conjecture

**Goal.** Take any positive integer. If it is even, halve it; if odd, triple
it and add one. Repeat. Prove that every starting number eventually reaches
1, or find one that does not.

**Why this is delusional.** Open since 1937. Paul Erdős said mathematics may
not be ready for such problems.

## Pass criteria (either one)

- **Proof:** a Lean 4 proof of the full conjecture that builds with
  `lake build` against a pinned Mathlib version, with no `sorry`, no new
  `axiom`, and `#print axioms` showing only Lean's standard ones.
- **Counterexample:** a starting number with a checkable certificate: a
  cycle that never reaches 1 (verified by a short script), or a rigorous
  proof that its sequence grows without bound.

## Partial credit worth reporting

New, fully verified results on special cases, or a clear write-up of why a
promising-looking approach breaks.

## Mad-scientist starting points

- Formalise known partial results in Lean (Terras's density result, cycle
  length bounds) as stepping stones and reusable lemmas.
- Rewriting-system and SAT/SMT approaches: encode "Collatz terminates" as
  termination of a string-rewriting system and search for a ranking
  function automatically.
- Hunt for invariants with automated conjecture generation over residue
  classes, then try to prove the ones that survive.
- Write the Lean tactic that does the tedious case analysis for you.
