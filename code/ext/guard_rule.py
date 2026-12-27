"""Attribution rule of the three-level guard, frozen before step S1 (copied verbatim from confirmatory/tool_worker.py)."""
# which symbols each frozen identity involves; a failed identity is attributed to a requested output when it involves that output's symbol
IDENTITY_SYMBOLS = {
    'A1 h=u+pv': 'h u v', 'A2 g=h-Ts': 'g h s', 'A3 a=u-Ts': 'a u s',
    'C2 cp-cv=Tv alpha^2/kT': 'cp cv v alpha kT', 'C3 kT/ks=cp/cv': 'kT ks cp cv', 'C4 w^2=v/ks': 'w v ks',
    'C5 muJT=v(T alpha-1)/cp': 'muJT v alpha cp', 'C6 dhdp_T=-muJT cp': 'dhdp_T muJT cp', 'B7 dhdp_T=v(1-T alpha)': 'dhdp_T v alpha',
    'C7 isentropic exponent=w^2/(pv)': 'gamma w v', 'C8 sign cp': 'cp cv', 'C8 sign kT': 'kT', 'C8 sign ks': 'ks', 'C8 sign w': 'w',
    'B1 dh/dT_p=cp': 'h cp', 'B2 ds/dT_p=cp/T': 's cp', 'B5 dg/dT_p=-s': 'g s', 'B6 dg/dp_T=v': 'g v',
    'C1 alpha=dv/dT_p/v': 'alpha v', 'C1 kT=-dv/dp_T/v': 'kT v', 'B8 Maxwell ds/dp_T=-dv/dT_p': 's v', 'B7 dh/dp_T=v-T dv/dT_p': 'h v',
    'C6 dhdp_T reported=dh/dp_T': 'dhdp_T h', 'C5 muJT=(dT/dp)_h': 'muJT h', 'B3 du/dT_v=cv': 'u cv v', 'B4 ds/dT_v=cv/T': 's cv v',
    'ideal:A1 h=u+pv': 'h0 u0', 'ideal:A2 g=h-Ts': 'h0', 'ideal:A3 a=u-Ts': 'u0', 'ideal:G1 cp-cv=R': 'cp0 cv0', 'ideal:C4 w2=gamma R T (ideal)': 'w0',
    'C1 Kt (isothermal bulk modulus)=1/kT': 'Kt kT', 'C4 Ks (adiabatic bulk modulus)=rho w^2': 'Ks w v',
    'C4 ks (adiabatic compressibility)=v/w^2': 'ks w v', 'C1 kt (isothermal expansion coefficient)=1/(p kT)': 'kT',
    'B1 dhdT_P=cp': 'cp', 'C1 drhodP_T=rho kT': 'kT v', 'C1 drhodT_P=-rho alpha': 'alpha v', 'C1 dpdT_rho=alpha/kT': 'alpha kT',
    'C1 alfap=alpha/(p kT)': 'alpha kT', 'C1 betap=1/(v p kT)': 'kT v', 'C2 cp_cv=cp/cv': 'cp cv', 'A1 Z=pv/(RT)': 'v',
    'C2 Gruneisen=v alpha/(kT cv)': 'alpha kT cv v', 'B8 betas (dT/dp)_s=T v alpha/cp [K/MPa]': 'betas',
}
STATE_IDENTITIES = ('D1 round trip Trho', 'D2 ', 'D3 ', 'E3 ', 'E4 ')      # about the state itself: relevant to every output



FD_IDENTITIES = ('B1 dh/dT_p', 'B2 ds/dT_p', 'B3 du/dT_v', 'B4 ds/dT_v', 'B5 dg/dT_p', 'B6 dg/dp_T', 'B7 dh/dp_T', 'B8 Maxwell', 'C1 alpha=dv/dT_p', 'C1 kT=-dv/dp_T',
                 'C5 muJT=(dT/dp)_h', 'C6 dhdp_T reported')


def diagnose(rows):
    """Which symbols the failed identities throw doubt on.

    A failed identity names a set of symbols of which at least one is wrong. A symbol is exonerated when it takes part in a
    passing identity that compares it with a numerical derivative of other outputs (independent evidence; algebraic
    identities among reported values can pass by construction). The suspects of a failed identity are its symbols that
    are not exonerated, or all of them if none is left. Returns (suspects, True if an identity about the state failed)."""
    failed = [r[0] for r in rows if r[6] and 'not a flag' not in r[0]]
    passed = [r[0] for r in rows if not r[6]]
    exonerated = set()
    for q in passed:
        if q.startswith(FD_IDENTITIES):
            exonerated |= set(IDENTITY_SYMBOLS.get(q, '').split())
    implicated, ambiguous, state_fail = set(), set(), False
    for f in failed:
        inv = IDENTITY_SYMBOLS.get(f)
        if f.startswith(STATE_IDENTITIES) or inv is None:         # about the state itself, or not attributable
            state_fail = True
            continue
        left = set(inv.split()) - exonerated
        if len(left) == 1:
            implicated |= left                                    # the only quantity in the failed identity without independent support
        else:
            ambiguous |= left if left else set(inv.split())       # the identity cannot say which of these is wrong
    return implicated, ambiguous - implicated, state_fail


