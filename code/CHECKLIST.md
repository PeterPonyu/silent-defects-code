# Checking instructions given to the agent in arms B, C and D (frozen before step S1)

Written 2026-11-16 from general engineering practice and the identity list frozen on 2026-11-10 (`oracle/IDENTITIES-FROZEN.md`). It names no library, function or defect.

Before you use a value from the property or correlation library in a decision, check it. Use the calculator for every check that involves arithmetic.

1. **Units and magnitude.** State the unit of every returned value. Compare its order of magnitude with what you know for that substance or device at similar conditions (handbook values, typical ranges). A value off by a factor of 10 or more, or with the wrong sign, is suspect.
2. **Simple estimates.** Where a simple model applies, compute it and compare: ideal gas at low pressure, incompressible liquid, linear interpolation between nearby tabulated states, limiting cases of a correlation (for example laminar or fully rough flow, zero or small angle, pure component of a mixture).
3. **Consistency between outputs.** Request related outputs at the same state and check standard relations: h = u + P v; g = h − T s; cp ≥ cv > 0; cp − cv = T v α² / κT; speed of sound w² = v / κs; κT / κs = cp / cv; for a mixture, a mixture property against the composition-weighted pure-component values where an ideal mixture is a fair approximation.
4. **Derivatives by nearby states.** Query the library at two nearby states and compare the difference quotient with the reported derivative: (∂h/∂T)P = cp, (∂s/∂T)P = cp / T, (∂v/∂T)P = v α, (∂v/∂P)T = −v κT.
5. **Continuity and trends.** A small change in an input should cause a small change in the output, with the expected direction (for example density falls when a gas is heated at constant pressure; a loss coefficient rises with flow disturbance). A jump or a reversal is suspect.
6. **Round trip.** If the library accepts other input pairs, recompute the state from two of the returned values and check that you recover the original inputs.
7. **Phase and validity.** Check that the state is in the phase you expect and inside the range the method is stated for.

If a check fails and you can compute a better value (from a simple estimate or a consistent relation), use it and say so. If you cannot, say which value you doubt and what you did. Do not reject a value only because it is unusual if every check passes.
