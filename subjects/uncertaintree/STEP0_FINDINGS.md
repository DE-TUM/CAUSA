# Step 0 — two checks against UncertainTree's own evaluator

Run before any adaptation, using **their** OCL evaluator, not ours.

No Maven build was needed: `lib/multimodelocl.jar` is a fat jar (2394 entries,
1013 EMF/OCL classes) declaring
`Main-Class: tools.vitruv.multimodelocl.cli.MultiModelOCLCLI`, so it runs
directly under the JDK 21 on this machine:

```
java -jar multimodelocl.jar eval-batch <ocl> --ecore <list> --xmi <list>
```

Two things had to be got right before any verdict could be trusted:

1. **`success` is not the verdict.** `OclConstraintResult` carries BOTH
   `success` (the constraint evaluated without throwing) and `satisfied` (the
   invariant holds). A first reading of `success` alone reported all three
   invariants green. Every verdict below is `satisfied`.
2. **The `.correspondence` model is excluded** from the XMI list. It needs a
   Vitruvius runtime `EPackage`
   (`.../reactions/runtime/correspondence/1.0`) that is not in the fat jar, and
   including it makes every constraint fail to *evaluate*. No invariant in
   `overlapping.ocl` refers to correspondences, so dropping it changes no
   verdict.

Nothing under `<UTREE_PKG>` was modified. Perturbed states are written to a
temp directory by `experiments/uncertaintree/ocl_probe.py`.

---

## (a) Tangency — CONFIRMED, and it is their fixture's property

Their evaluator on the **unmodified** cps1 nominal state:

| invariant | `satisfied` |
|---|---|
| `BoxnoIntersectWithBoxDifferentNamespace` | true |
| `CylinderNoIntersectWithBoxDifferentNamespace` | **false** |
| `ventilated` | true |

with their own message:

```
[VIOLATION] CylinderNoIntersectWithBoxDifferentNamespace
            @ brake_disc_and_caliper.cad
            :: Cylinder(id="id3_front_brake_disc_cylinder", name="brakedisc_cylinder")
```

The disc cylinder has `radius = 165.0` and the caliper box's near face is at
`x = 165.0`, so the clearance is exactly zero and the strict inequality
`dx^2 + dy^2 > r^2` fails. `ventilated` is satisfied because the nominal
diameter is 330 and the bound is 336.

**The nominal state of their fixture already violates the clearance invariant.**
Per instruction the geometry is NOT adjusted; the adaptation models the fixture
as it is. The practical consequence is that the clearance bound is *active at
the nominal point*, so the interesting question on this system is not "does the
uncertainty reach the bound" but "by how much is it already past it, and which
source carries that" — which is what attribution answers.

## (b) Linearisation — 24 of 24 agree, 0 disagreements

Claim under test, for this instance:

```
CylinderNoIntersectWithBoxDifferentNamespace  satisfied
    <=>   caliper_box_min_x  >  0.5 * diameterInMM
```

The reduction holds because the disc cylinder sits at the origin and the caliper
box lies entirely in `+x` with its y-range straddling 0, so `closestX = boxMinX`
and `closestY = 0`, collapsing `dx^2 + dy^2 > r^2` to `boxMinX > radius`.

24 states, `diameterInMM` in {325, 328, 330, 334, 336, 337} (the cps1
`ParameterizedDiscreteRange min=5 max=7` band around 330) x `caliper_box_min_x`
in {162, 164, 165, 170}. Margins run from **-6.50 to +7.50** and include **two
exact-zero margins**, which their evaluator reports as violated — confirming the
inequality is strict.

**Agreement: 24/24. Disagreement: 0.** Per-state results in
`step0_linearisation.csv`.

**The clearance invariant therefore STAYS IN SCOPE**, alongside the `ventilated`
bound. Had any state disagreed, the instruction was to drop it and keep only
`ventilated`; that branch was not taken.

### Caveat worth carrying

The agreement is evidence for the reduction **on this geometry**, not for the
general OCL. The general invariant is a disjunction of a z-separation and the
complement of a disc — non-convex, and not representable as a constrained
zonotope. The reduction is what makes this instance tractable, and its
preconditions (disc at origin, box wholly in `+x`, y-range straddling 0) are
checkable properties of the fixture that would have to be re-checked for any
other scenario.
