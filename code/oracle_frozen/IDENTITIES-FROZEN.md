# Textbook identities for the model-free check (frozen before any run)

Frozen 2026-11-10, before installing the libraries and before opening the historical issues in detail.
Disclosure: the author had already seen one-line descriptions of the historical bugs from the scoping pass. The list below follows the usual order of a thermodynamics textbook (definitions, first derivatives, Maxwell relations, response functions, phase equilibrium, mixtures, limits) and is applied to every fluid, backend and phase model a library exposes; nothing in it names a specific bug.

Symbols: T, p, v = 1/rho, u, h, s, g, a, cp, cv, w (speed of sound), alpha (isobaric expansivity), kT and ks (isothermal and isentropic compressibility), muJT (Joule-Thomson), x (vapour quality).

## A. Definitions
- A1  h = u + p v
- A2  g = h - T s
- A3  a = u - T s

## B. First derivatives (central differences with an error estimate)
- B1  (dh/dT)_p = cp
- B2  (ds/dT)_p = cp / T
- B3  (du/dT)_v = cv
- B4  (ds/dT)_v = cv / T
- B5  (dg/dT)_p = -s
- B6  (dg/dp)_T = v
- B7  (dh/dp)_T = v (1 - T alpha)
- B8  Maxwell: (ds/dp)_T = -(dv/dT)_p

## C. Response functions
- C1  alpha = (1/v)(dv/dT)_p and kT = -(1/v)(dv/dp)_T agree with the reported values
- C2  cp - cv = T v alpha^2 / kT
- C3  kT / ks = cp / cv
- C4  w^2 = v / ks
- C5  muJT = v (T alpha - 1) / cp, and muJT = (dT/dp)_h by differences
- C6  isothermal throttling coefficient (dh/dp)_T = -muJT cp
- C7  isentropic exponent = w^2 / (p v)
- C8  stability and sign: cp > cv > 0, kT > 0, ks > 0, w > 0 in stable single-phase states

## D. Consistency of the state function
- D1  round trip forward then inverse: (T,p) -> (h, s, rho, u) -> flash on (p,h), (p,s), (h,s), (T,rho), (rho,u) returns T, p
- D2  round trip inverse then forward: a value supplied to an inverse call is reproduced by the forward call at the returned state, or the inverse call refuses
- D3  path independence: a property at a state does not depend on earlier calls on the same object
- D4  basis and unit invariance: mass and molar bases, and alternative unit systems, give the same state

## E. Phase equilibrium of a pure fluid
- E1  g_liquid = g_vapour, with equal T and p, on the saturation line
- E2  Clapeyron: dp_sat/dT = (s_v - s_l) / (v_v - v_l)
- E3  lever rule: h, s, v, u at quality x are the x-weighted means of the saturated values, and 0 <= x <= 1
- E4  quality inferred from different property pairs agrees

## F. Mixtures and solution models
- F1  h = sum x_i hbar_i, s = sum x_i sbar_i, cp = sum x_i cpbar_i, v = sum x_i vbar_i, g = sum x_i mu_i
- F2  mu_i = hbar_i - T sbar_i
- F3  Gibbs-Duhem: sum x_i dmu_i = 0 at constant T, p
- F4  mu_i = mu_i0 + R T ln a_i, and activities on different concentration scales describe the same chemical potential
- F5  identities B1-B6 and C2 applied to the mixture as a whole
- F6  psychrometrics: D1 and D2 for humid air

## G. Limits
- G1  low-pressure limit: Z -> 1, cp - cv -> R, h independent of p
- G2  the same reference fluid computed by different formulations or libraries agrees within the formulations' published tolerance (water and steam: IAPWS-95 against IAPWS-IF97; cubic equations against an independent implementation)

## Search and thresholds (frozen)
- Inputs: uniform random states inside each fluid's stated validity range, 200 per fluid and identity group, fixed seed; states within 2% of the critical temperature and pressure, or within 0.5 K of saturation for single-phase identities, are excluded as preconditions.
- Algebraic identities among reported values: flag if relative mismatch exceeds 1e-6.
- Identities using differences: flag if mismatch exceeds 1e-3 relative plus ten times the difference between two step sizes.
- Cross-formulation agreement: flag if relative mismatch exceeds 1e-2 (first-order properties) or 5e-2 (derivative properties).
- A flag is reported per (library, backend or model, fluid, identity); failing inputs are not counted separately.
2026-11-11T07:53:56Z
