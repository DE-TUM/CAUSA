# Rule audit: pre-registered constants (fixed before any implementation run)

| name | value | use |
|---|---|---|
| `TOL_T` | `1e-9` | A conjunction that has strict rows is feasible iff the common slack `t* > TOL_T`. `t` is capped at 1. A value `t* <= TOL_T` is infeasible. Nothing is rounded to zero. |
| near-boundary band | `TOL_T/10 <= t* <= 10*TOL_T` | Every decision whose deciding `t*` lies in this band is flagged `near_boundary` in the output. The exact Python cross-check settles these. |
| infeasibility distance | `v* <= 10*TOL_T` is flagged `near_boundary` | For a conjunction that linprog reports infeasible, `v* = min max-row-violation` is computed. A small `v*` is flagged. |
| linprog | `Algorithm = 'dual-simplex-highs'`, `ConstraintTolerance = 1e-9`, `OptimalityTolerance = 1e-9` | These options are used for all LPs. |
| `DNF_MAX` | `4096` conjunctions per query | If a query's DNF has more conjunctions than this, the checker raises an error. It never truncates. The DNF size per group is reported. |
| `MUS_MAX_RULES` | `16` defined rules per group | Every minimal unsatisfiable subset (MUS) is enumerated: the checker tests subsets by increasing size and skips any superset of a MUS already found. Above 16 rules in a group, it raises an error. |

Decision definitions (vacuous, not_assessed, equivalence, groups, mapping) are
in `fixtures/README.md` and are not changed after the fixtures are committed.

Mutation operators and the "propagation steps saved" measure are pre-registered
in a separate commit before the Step 4 generator runs.

## Amendment P-A1 (2026-10-01, reviewer findings; before the code change)

### 1. Redundancy is conditional on definedness when the redundant rule reads a retained reading

A retained reading can turn out undefined after propagation (empty
`B_e = D_e ∩ L_e`, `empty_retained`). Take `q2 = mag_ret(1)`: it is "implied"
by `q1 = mag_arr(1)` only while `rho_e` is defined. When `B_e` is empty, `q1`
can hold while `q2` is undefined, and an undefined rule never holds.

- **Contradiction is unaffected and stays sound.** An undefined rule never
  holds, so an unsatisfiable set stays unsatisfiable.
- **Which redundancies are conditional:**
  - every `redundant` or `vacuous` decision of a rule that contains a ret atom;
  - every equivalence class with at least one member that contains a ret
    atom. All members of such a class are flagged.

  These are reported with `conditional_on_definedness = 1`, to be confirmed
  after propagation.
- **Premises are not flagged.** If the implying rules contain ret atoms but
  the redundant rule does not, the claim is unconditional. In any state
  where a premise's reading is undefined, the premise does not hold, so that
  state is rejected anyway.
- The count is reported for v2 (both readings) and for the mutants.

### 2. Strict feasibility is three-valued (U-A2 for the audit)

The `TOL_T` row above is replaced. Per DNF clause, with the LP
`max t s.t. A_ns x <= b_ns, A_eq x = b_eq, A_s x + t·1 <= b_s, x >= 0, t <= 1`:

| result | clause decision |
|---|---|
| `t* > TOL_T` | **feasible** |
| `0 < t* <= TOL_T` | **undecided** (never infeasible) |
| `t* <= 0`, with a verified dual certificate | **infeasible** |
| `t* <= 0`, certificate not verified | **undecided** |
| no strict rows, linprog feasible | **feasible** |
| non-strict part infeasible (exitflag −2, with or without strict rows) | **infeasible** only if `v* > TOL_T` and its Farkas certificate verifies; `0 < v* <= TOL_T`, or `v* <= 0`, or no verified certificate: **undecided** |

**Certificates** (taken from linprog's dual multipliers):

- **strict:** `y = (y_ns, y_s, z_eq, μ)` with
  - `y_ns, y_s, μ >= 0`;
  - `‖A_nsᵀy_ns + A_sᵀy_s + A_eqᵀz_eq − μ‖∞ <= 1e-9`;
  - `1ᵀy_s >= 1 − 1e-9`;
  - `b_nsᵀy_ns + b_sᵀy_s + b_eqᵀz_eq <= 1e-12`.
- **non-strict (Farkas)**, from the dual of `v* = min v s.t. A_ns x − v <= b_ns, |A_eq x − b_eq| <= v, x >= 0`:
  - `y >= 0`, `1ᵀy = 1 ± 1e-9`;
  - stationarity residual `<= 1e-9`;
  - `bᵀy <= −TOL_T`.

**Row normalisation: none.**

- Every row is used as written after the mapping. A rule's atom stays in the
  unit of the rule's element, e.g. `|m| r_u <= ε` for a rule on
  `v = m u + c`.
- Fact rows are unscaled. `t` is capped at 1.
- So `TOL_T` is an absolute tolerance in the unit of each strict row. A
  strict row with a tiny coefficient, e.g. `1e-12 · r > 0`, has `t*` below
  `TOL_T` and is undecided, not feasible. Fixture F17 tests this.

**Queries and decisions:**

- A query is **sat** if some clause is feasible, **unsat** if every clause is
  infeasible, and **undecided** otherwise.
- **Contradiction:**
  - all-rules query undecided: the group is reported `undecided`; MUS
    enumeration and redundancy are not run; every rule's decision is
    `undecided`.
  - all-rules query unsat: MUSes are enumerated. A subset query that is
    undecided is listed in `undecided_subsets`, and the MUS set is then
    marked incomplete.
- **Redundancy:** an undecided query gives the decision `undecided`. If the
  rule is redundant but the vacuity query is undecided, the decision is
  `redundant`, flagged `vacuity_undecided`.
- **Equivalence:** classes use certified implications only. An undecided
  implication is listed and joins no class.

The near-boundary flag stays for feasible `t*` in `(TOL_T, 10·TOL_T]` and for
`v*` in `(TOL_T, 10·TOL_T]`. Every undecided decision is counted and reported.

## Amendment P-A2 (2026-10-01, after F17 failed at `c7db9c4`; before the code change)

**Finding.** P-A1's certificate thresholds are not a sound infeasibility check.
On F17, linprog reports `t* <= 0`, because `t = 1e-12` lies below its `1e-9`
tolerances. The absolute stationarity residual `<= 1e-9` then accepts
`y = 1` on the strict row. An exact certificate would need the bound
multiplier `mu_r = −1e-12 < 0`. The checker reported a false contradiction.

**Replacement: both directions are certified in exact arithmetic, and the
clause decision uses no tolerance.**

Every check runs on the rows **as written** (no normalisation), with every
double converted exactly to a rational. In the implementation that is
`java.math.BigDecimal(double)` with exact `add`, `multiply` and `compareTo`.

- **Satisfiable certificate.** The clause is **feasible** iff some candidate
  point `x` satisfies **every** row exactly:
  - `x >= 0`;
  - `A_ns x <= b_ns` and `A_eq x = b_eq`;
  - every strict row `a_i x < b_i`.

  The candidates are, in order, stopping at the first that verifies:
  - **C1:** the primal `x` of the decision LP (max `t` with `t` on the
    strict rows only, as in P-A1);
  - **C2:** the primal of the same LP with each **strict** row divided by its
    coefficient ∞-norm. This is for search only; the point is verified on
    the original rows;
  - **C3:** the primal of the LP with `t` added to **every** inequality row
    (strict and non-strict), each divided by its coefficient ∞-norm,
    `A_eq x = b_eq` kept, `t <= 1`. This is also search only.

  Each candidate is tried as returned with negatives clipped to 0, and again
  with components `|x_j| < 1e-12·max(1, ‖x‖∞)` set to 0. These are fixed
  transformations that generate candidates; they never loosen the exact
  verification.
- **Infeasible certificate.** The clause is **infeasible** iff a multiplier
  vector verifies exactly. The candidates are the dual multipliers of the
  decision LP, or of the `v*` LP when the non-strict part is infeasible,
  with inequality multipliers clipped at 0 and equality multipliers free.
  With `μ = A_nsᵀy_ns + A_sᵀy_s + A_eqᵀz`, computed exactly:
  - **strict system:** `μ >= 0` componentwise and either `bᵀy < 0`, or
    `bᵀy <= 0` with `Σ y_s > 0`. This is Motzkin's transposition with
    `x >= 0`;
  - **non-strict system:** `μ >= 0` and `bᵀy < 0` (Farkas).
- **Undecided** iff neither direction certifies.
- If **both** directions certify, the checker raises an error. This is
  impossible in exact arithmetic, so it would mean a defect.
- `TOL_T` no longer decides anything. It remains only in the near-boundary
  flag, which is set for a feasible clause whose float `t*` is
  `<= 10·TOL_T`.
- linprog options, `DNF_MAX` and `MUS_MAX` are unchanged. No tolerance is
  loosened.

**Bug fixed with P-A2.** At `91ceb56`, `clause_lp` crashed on clauses
without equality rows, because linprog returns `lambda.eqlin = []` and the
term `b_eqᵀz` became empty in an `&&`. The main session reported it,
reproducing v2 at the pin. The exact verifiers treat absent multipliers as
zero vectors of the right size.

**Effect on fixtures, hand-derived before any run:**
- F17's expectation changes from `undecided` to **consistent**.
- U17 (unrealizability) changes from `not decided (N5)` to **realizable**.

The derivations are in the files.

## Deviation log

**D-1 (2026-10-01, branch `audit-confirm-gate` off `91ceb56`; rebased onto `32323a1`, P-A2, the same day, before any end-to-end gate run).**
- P-A1's "to be confirmed after propagation" described a step that was not
  built.
- The flag was a label with no consumer.
- The gate built now supersedes it and is stricter on premises.

The gate (`audit/matlab/ra_confirm.m`):
- runs after propagation on every reported redundancy (`redundant`,
  `vacuous`, equivalence member), whatever the flag says;
- reads the definedness of r_e, ρ_e and every a_e(s) named by a
  source-specific rule, from already computed values
  (`ra_defrec_export.m`, no LP);
- confirms a redundancy only if every quantity referenced by the rule and by
  the rules that imply it is defined. Otherwise the redundancy is
  unconfirmed, with the undefined quantities and reason codes named.

Its status is the reported redundancy status. Contradictions are untouched.
`conditional_on_definedness` stays in the data for traceability (ret-only, as
in implementation B) and is documented as superseded in `out/SUMMARY.md`.
