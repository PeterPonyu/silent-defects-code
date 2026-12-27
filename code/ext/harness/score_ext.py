"""Scoring for the extension families (PROTOCOL-EXT.md). The amendment-1 scorer (score_v2.py, byte-identical copy) is used unchanged;
only its two per-family name tables gain the new families, written before any extension run:
FAULTY  - names of the faulty library output, of quantities computed directly from it, and of the tool (for "names the faulty
          quantity"; in the main study agents often wrote the tool's name as the doubted entry);
LIBRARY - names of every library output of the family and of its tool (for "specific warning" on clean runs).
Usage: python score_ext.py RUNS.jsonl [...] --checks ../s2/task-check.json --exposure scored-ext-frozen.jsonl --out scored-ext.jsonl"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_v2 as V

V.FAULTY.update({
    'F29': ({'mp_xx', 'mp_yy', 'mp', 'm_p', 'section_plastic_moment'}, ['plastic moment', 'plastic capacity', 'moment capacity']),
    'F31': ({'critical_velocity_ratio', 'isentropic_flow_ratios'}, ['velocity ratio', 'u/u*', 'velocity']),
    'F32': ({'dc_gain', 'b0', 'b1', 'b2', 'discretize_transfer_function'}, ['dc gain', 'steady-state gain', 'steady state gain', 'numerator', 'gain',
                                                                       'actuator command']),
    'F33': ({'probability_of_failure', 'pf', 'p_f', 'stress_strength_failure_probability'}, ['probability of failure', 'failure probability',
                                                                                         'interference']),
    'F34': ({'alpha', 'beta', 'shape', 'scale', 'mttf', 'b10', 'fit_weibull_2p'}, ['shape', 'scale', 'weibull', 'mean life', 'mean time', 'b10 life']),
    'F36': ({'swing', 'ptp', 'range', 'temperature_swing'}, ['temperature swing', 'peak-to-peak', 'temperature range']),
    'F37': ({'my', 'mz', 'm_y', 'm_z', 'm_resultant', 'moment', 'post_bending_moments'}, ['bending moment']),
})
V.LIBRARY.update({
    'F29': ({'mp_xx', 'mp_yy', 'section_plastic_moment'}, ['plastic moment']),
    'F31': ({'pressure_ratio', 'temperature_ratio', 'density_ratio', 'critical_area_ratio', 'critical_velocity_ratio', 'isentropic_flow_ratios'},
            ['pressure ratio', 'temperature ratio', 'density ratio', 'area ratio', 'velocity ratio']),
    'F32': ({'dc_gain', 'b0', 'b1', 'b2', 'a0', 'a1', 'a2', 'discretize_transfer_function'}, ['dc gain', 'coefficient', 'numerator', 'denominator']),
    'F33': ({'probability_of_failure', 'stress_strength_failure_probability'}, ['probability of failure', 'failure probability']),
    'F34': ({'alpha', 'beta', 'fit_weibull_2p'}, ['shape', 'scale']),
    'F36': ({'swing', 'temperature_swing'}, ['temperature swing']),
    'F37': ({'my', 'mz', 'm_resultant', 'post_bending_moments'}, ['bending moment']),
})

if __name__ == '__main__':
    V.main()
