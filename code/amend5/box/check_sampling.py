"""Check that a vLLM 0.32.0 server samples with the model's generation configuration (amendment 5, step E). A request that leaves a
sampling field out gets the server's default for it (ChatCompletionRequest.to_sampling_params: request, then server default, then
vLLM's neutral value); with --generation-config auto the server defaults come from generation_config.json and are announced once at
start-up in the line "Default vLLM sampling parameters have been overridden by the model's `generation_config.json`: `{...}`"
(vllm/config/model.py, get_diff_sampling_param). For every sampling field, the value the server will use (announced, else neutral)
must equal the model's (generation_config.json, else neutral). A max_new_tokens there only replaces a missing request max_tokens in
0.32.0 (entrypoints get_max_tokens), and the writers always send one, so it is reported, not compared.
Usage: python3 box/check_sampling.py MODEL_DIR SERVER_LOG   (prints both sides; exit 1 if any field differs)"""
import ast, json, os, re, sys

NEUTRAL = {'repetition_penalty': 1.0, 'presence_penalty': 0.0, 'frequency_penalty': 0.0, 'temperature': 1.0, 'top_p': 1.0, 'top_k': 0,
           'min_p': 0.0}                                   # _DEFAULT_SAMPLING_PARAMS of the 0.32.0 chat-completions request
LINE = re.compile(r"Default vLLM sampling parameters have been overridden by the model's `generation_config\.json`: `(\{.*?\})`")


def effective(d):
    out = {k: d[k] if d.get(k) is not None else v for k, v in NEUTRAL.items()}
    out['top_k'] = max(int(out['top_k']), 0)              # 0 and -1 both mean no top-k
    return out


def main():
    model_dir, log = sys.argv[1], sys.argv[2]
    p = os.path.join(model_dir, 'generation_config.json')
    cfg = json.load(open(p)) if os.path.exists(p) else {}
    text = open(log, errors='replace').read()
    found = [ast.literal_eval(m.group(1)) for m in LINE.finditer(text)]
    announced = found[-1] if found else {}
    model, server = effective(cfg), effective(announced)
    print('generation_config.json:', json.dumps(cfg, sort_keys=True))
    print('announced by the server:', announced if found else 'nothing (the neutral values apply)')
    for line in text.splitlines():
        if 'non-default args' in line:
            print('server arguments:', line.split('non-default args:', 1)[-1].strip()[:3000])
    diff = {k: (model[k], server[k]) for k in NEUTRAL if model[k] != server[k]}
    print('sampling used for requests without sampling fields:', json.dumps(server, sort_keys=True))
    if cfg.get('max_new_tokens') is not None or 'max_tokens' in announced:
        print(f"note: max_new_tokens {cfg.get('max_new_tokens')} in generation_config.json; requests send max_tokens, so it is not used")
    if diff:
        print('MISMATCH (model, server):', diff)
        return 1
    print('OK: the server samples with the model\'s generation configuration')
    return 0


if __name__ == '__main__':
    sys.exit(main())
