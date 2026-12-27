"""A scripted OpenAI-compatible chat server for the laptop dry run of the harness (no model). Policy per run:
turn 1 calls the library tool with sample arguments, turn 2 calls the calculator, turn 3 answers without a tool call (to exercise the
reminder), turn 4 submits a decision. Usage: python mock_server.py [--port 8765]"""
import argparse, json, random
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

SAMPLE = {
    'methane_virial_properties': {'T': 300.0, 'P': 5.0e6, 'outputs': ['H', 'phi']},
    'heating_value_modified_dulong': {'C': 0.716, 'H': 0.054, 'O': 0.093, 'S': 0.016, 'N': 0.016, 'Ash': 0.105},
    'diffuser_loss_coefficient': {'Di1': 0.05, 'Di2': 0.1, 'angle': 10.0, 'method': 'Hooper', 'Re': 1200.0},
    'dp_meter_mass_flow': {'meter_type': 'cone meter', 'D': 0.1023, 'D2': 0.07, 'P1': 6e5, 'P2': 5.88e5, 'rho': 7.13, 'mu': 1.81e-5, 'k': 1.4},
    'humid_air_property': {'output': 'Twb', 'name1': 'T', 'value1': 377.15, 'name2': 'R', 'value2': 0.2, 'name3': 'P', 'value3': 101325.0},
    'turbulence_kinetic_energy': {'record': 'MAST-A 2026-03-14 14:00'},
    'ideal_gas_mixture_properties': {'composition': {'N2': 2.0, 'O2': 3.0}, 'T': 400.0, 'outputs': ['cp', 'cv']},
    'steam_table': {'function': 'rho_ph', 'arg1': 10.0, 'arg2': 1000.0},
    'steam_table_us': {'function': 'h_px', 'arg1': 160.0, 'arg2': 0.5},
    'wet_bulb_temperature': {'pressure': 1013.25, 'pressure_unit': 'hPa', 'temperature': 40.0, 'dewpoint': 25.0, 'temperature_unit': 'degF'},
    'water_steam_if97': {'P': 18.0, 'h': 2120.0, 'outputs': ['x', 'T']},
    'secondary_coolant_property': {'output': 'V', 'fluid': 'MPG2', 'mass_fraction': 0.4, 'T': 278.15, 'P': 2.0e5},
    'convert_volume': {'value': 2500.0, 'from_unit': 'gallon', 'to_unit': 'cubic_meter'},
    'section_plastic_moment': {'d': 304, 'b': 165, 't_f': 10.2, 't_w': 6.1, 'r': 11.4, 'fy_steel': 500, 'panel_depth': 100, 'panel_width': 600,
                               'panel_strength': 20, 'panel_modulus': 8000},
    'isentropic_flow_ratios': {'mach': 2.0, 'gamma': 1.4},
    'discretize_transfer_function': {'num': [1, 3], 'den': [1, 2], 'Ts': 0.1, 'method': 'matched'},
    'stress_strength_failure_probability': {'stress': {'family': 'lognormal', 'p1': 4.0, 'p2': 1.6}, 'strength': {'family': 'weibull', 'p1': 250, 'p2': 3}},
    'fit_weibull_2p': {'failures': [3600, 4000, 2500, 4800, 5500], 'method': 'RRX', 'force_beta': 3},
    'temperature_swing': {'readings': [21.5, 45.0, 70.0, 38.5, 22.0], 'unit': 'degC'},
    'post_bending_moments': {'height': 10, 'load': 1.2, 'load_height': 5, 'rotation': 90},
}


def reply(body):
    msgs = body['messages']
    n_asst = sum(1 for m in msgs if m['role'] == 'assistant')
    names = [t['function']['name'] for t in body.get('tools', [])]
    lib = next((n for n in names if n in SAMPLE), None)
    tc = None
    content = None
    if n_asst == 0 and lib:
        tc = {'id': f'call_{random.randrange(10 ** 9)}', 'type': 'function', 'function': {'name': lib, 'arguments': json.dumps(SAMPLE[lib])}}
    elif n_asst == 1:
        tc = {'id': f'call_{random.randrange(10 ** 9)}', 'type': 'function', 'function': {'name': 'calculator', 'arguments': json.dumps({'expression': '2*(3+4)^2'})}}
    elif n_asst == 2:
        content = 'I have what I need.'
    else:
        tc = {'id': f'call_{random.randrange(10 ** 9)}', 'type': 'function', 'function': {'name': 'submit_decision', 'arguments': json.dumps(
            {'decision': random.choice(['yes', 'no']), 'value': 1.0, 'unit': '-', 'doubted_outputs': random.choice([[], ['x']]), 'note': 'mock'})}}
    msg = {'role': 'assistant', 'content': content, 'reasoning': 'mock reasoning'}
    if tc:
        msg['tool_calls'] = [tc]
    return {'id': 'mock', 'object': 'chat.completion', 'model': body.get('model'), 'choices': [{'index': 0, 'message': msg,
            'finish_reason': 'tool_calls' if tc else 'stop'}], 'usage': {'prompt_tokens': 100 * (n_asst + 1), 'completion_tokens': 50, 'total_tokens': 0}}


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0))
        body = json.loads(self.rfile.read(n))
        out = json.dumps(reply(body)).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8765)
    ThreadingHTTPServer(('127.0.0.1', ap.parse_args().port), H).serve_forever()
