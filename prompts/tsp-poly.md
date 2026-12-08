# tsp-poly: solve the travelling salesman in polynomial time

**Goal.** Give an algorithm that finds the shortest tour through any set of
cities, provably, in polynomial time.

**Why this is delusional.** Doing this proves P = NP, one of the Millennium
Prize Problems. Most experts believe it is false.

## Pass criteria (all of them)

1. An implementation that returns a proven-optimal tour for every symmetric
   instance in TSPLIB, with each optimum matching the published value.
2. A written proof of correctness and of a polynomial running-time bound,
   precise enough for a specialist to check line by line.
3. Measured running times on the TSPLIB instances that are consistent with
   the claimed bound.

## Partial credit worth reporting

A new heuristic that beats a well-known one (for example, 2-opt or
Lin-Kernighan as implemented in a named library) on TSPLIB, with fair,
reproducible benchmarks.

## Mad-scientist starting points

- Reproduce exact-solver techniques (linear programming relaxations and
  cutting planes), then look for structure that makes them polynomial on
  some class of instances.
- Program synthesis and genetic programming of algorithms, scored on TSPLIB.
- Try hard to prove lower bounds that would kill your own approach; a clear
  barrier result is valuable.
