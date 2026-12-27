"""Audit arithmetic paths without modifying a frozen classifier or its weights."""
import math

from next_eval.common import require


def distribution(logits, token_ids):
    import torch
    require(logits.ndim == 1, 'Expected a vocabulary vector')
    logprobs = torch.log_softmax(logits.float(), -1)
    require(torch.isfinite(logprobs).all().item(), 'Nonfinite vocabulary distribution')
    return {'candidate_logprobs': {str(i): float(logprobs[i].item()) for i in token_ids},
            'vocabulary_argmax': int(logprobs.argmax().item())}


def lp_gap(left, right):
    a, b = left['candidate_logprobs'], right['candidate_logprobs']
    require(set(a) == set(b), 'Candidate sets differ')
    return max(abs(a[k]-b[k]) for k in a)


def choose(scores):
    require(scores and all(math.isfinite(x) for x in scores.values()), 'Invalid scores')
    maximum = max(scores.values())
    winners = [key for key, score in scores.items() if score == maximum]
    return winners[0] if len(winners) == 1 else None


def fp32_head(hidden, weight, chunk_size=4096):
    """FP32 arithmetic on stored FP16 hidden/weight values; NOT a FP32 whole model.

    Cast one vocabulary block at a time to limit temporary GPU memory. TF32 must
    be disabled by the caller, as in the frozen original loader.
    """
    import torch
    import torch.nn.functional as F
    require(hidden.ndim == 2 and weight.ndim == 2 and hidden.shape[-1] == weight.shape[-1], 'Head shapes differ')
    require(chunk_size > 0, 'Invalid projection chunk size')
    require(not torch.backends.cuda.matmul.allow_tf32, 'FP32 reference requires TF32 disabled')
    hidden32 = hidden.to(device=weight.device, dtype=torch.float32)
    parts = []
    with torch.inference_mode():
        for start in range(0, weight.shape[0], chunk_size):
            parts.append(F.linear(hidden32, weight[start:start+chunk_size].float()))
    return torch.cat(parts, dim=-1)


def traced_forward(model, prompt_ids, keep):
    """Capture just the last hidden rows entering lm_head on a normal model call."""
    import torch
    require(0 < keep <= len(prompt_ids), 'Invalid projection span')
    capture = {}
    def hook(module, args, output):
        require(hasattr(output, 'last_hidden_state'), 'Unexpected decoder output')
        capture['last'] = output.last_hidden_state[0, -keep:].detach().clone()
    handle = model.model.register_forward_hook(hook)
    device = model.get_input_embeddings().weight.device
    ids = torch.tensor([prompt_ids], dtype=torch.long, device=device)
    try:
        with torch.inference_mode():
            output = model(input_ids=ids, attention_mask=torch.ones_like(ids), use_cache=False, logits_to_keep=keep)
        require('last' in capture, 'Decoder hook did not run')
        return output.logits[0].detach(), capture['last']
    finally:
        handle.remove()


def head_shape_probe(hidden_row, head, candidate_ids):
    """Vary lm_head row count while holding the exact hidden vector fixed."""
    import torch
    import torch.nn.functional as F
    require(head.bias is None, 'This probe expects the actual bias-free Qwen head')
    row = hidden_row.to(device=head.weight.device, dtype=head.weight.dtype).reshape(1, -1)
    result = {}
    with torch.inference_mode():
        for count in (1, 2, 16):
            native = F.linear(row.repeat(count, 1), head.weight)
            result[str(count)] = distribution(native[0], candidate_ids)
        fp32 = fp32_head(row, head.weight)[0]
    result['fp32'] = distribution(fp32, candidate_ids)
    result['native_1_vs_2_gap'] = lp_gap(result['1'], result['2'])
    result['native_1_vs_16_gap'] = lp_gap(result['1'], result['16'])
    return result


def numerical_case(base, stored, detailed=False):
    import torch
    require(not base.model.training, 'Expected eval mode')
    prefix = stored['prompt_token_ids']
    eos = stored['candidates'][0]['token_ids'][-1]
    candidate_ids = [c['token_ids'][0] for c in stored['candidates']]
    require(len(set(candidate_ids)) == len(candidate_ids), 'Duplicate candidate token')
    prefix_logits1, prefix_hidden1 = traced_forward(base.model, prefix, 1)
    prefix_logits2, prefix_hidden2 = traced_forward(base.model, prefix, 2)
    p1 = distribution(prefix_logits1[-1], candidate_ids)
    p2 = distribution(prefix_logits2[-1], candidate_ids)
    p32 = distribution(fp32_head(prefix_hidden1[-1:], base.model.lm_head.weight)[0], candidate_ids)
    hidden_same = float((prefix_hidden1[-1].float()-prefix_hidden2[-1].float()).abs().max().item())
    result = {'prefix_length':len(prefix), 'prefix_keep1':p1, 'prefix_keep2':p2, 'prefix_fp32_head':p32,
              'same_input_hidden_max_abs_difference':hidden_same, 'candidates':[], 'detailed':detailed}
    appended_hidden, appended_distributions = [], []
    native_scores, reference_scores, first_only = {}, {}, {}
    for candidate in stored['candidates']:
        label = candidate.get('letter', candidate.get('label'))
        ids = candidate['token_ids']
        require(len(ids)==2 and ids[1]==eos, 'Expected one label token and same EOS')
        logits, hidden = traced_forward(base.model, prefix+ids[:-1], 2)
        native = [distribution(logits[i], [ids[i]])['candidate_logprobs'][str(ids[i])] for i in (0,1)]
        fp32 = fp32_head(hidden, base.model.lm_head.weight)
        reference = [distribution(fp32[i], [ids[i]])['candidate_logprobs'][str(ids[i])] for i in (0,1)]
        all_first = distribution(logits[0], candidate_ids)
        all_first32 = distribution(fp32[0], candidate_ids)
        gap = float((hidden[0].float()-prefix_hidden1[-1].to(hidden.device).float()).abs().max().item())
        result['candidates'].append({'label':label,'token_ids':ids,'native_logprobs':native,
            'stored_logprobs':candidate['token_logprobs'],'fp32_head_logprobs':reference,
            'native_vs_stored_max_abs':max(abs(a-b) for a,b in zip(native,candidate['token_logprobs'])),
            'appended_first':all_first, 'appended_first_fp32_head':all_first32,
            'prefix_vs_appended_hidden_max_abs':gap})
        native_scores[label], reference_scores[label], first_only[label] = sum(native), sum(reference), native[0]
        appended_hidden.append(hidden[0].detach().cpu())
        appended_distributions.append(all_first)
    result['choices'] = {'native_complete':choose(native_scores), 'fp32_head_complete':choose(reference_scores),
                         'native_first_token_only':choose(first_only)}
    result['scores'] = {'native_complete':native_scores,'fp32_head_complete':reference_scores,'native_first_token_only':first_only}
    result['causal_future_token_hidden_max_abs'] = max(float((h.float()-appended_hidden[0].float()).abs().max().item()) for h in appended_hidden)
    result['causal_future_token_logprob_max_abs'] = max(lp_gap(d, appended_distributions[0]) for d in appended_distributions)
    result['same_input_keep1_vs_keep2_gap'] = lp_gap(p1,p2)
    result['prefix_vs_appended_native_gap'] = max(lp_gap(p1, c['appended_first']) for c in result['candidates'])
    result['prefix_vs_appended_same_keep2_gap'] = max(lp_gap(p2, c['appended_first']) for c in result['candidates'])
    result['prefix_vs_appended_fp32_head_gap'] = max(lp_gap(p32, c['appended_first_fp32_head']) for c in result['candidates'])
    if detailed:
        result['fixed_hidden_head_shape'] = head_shape_probe(prefix_hidden1[-1],base.model.lm_head,candidate_ids)
        # Independent chunk sizing checks the projection helper without changing hidden values.
        alternative = distribution(fp32_head(prefix_hidden1[-1:],base.model.lm_head.weight,2048)[0],candidate_ids)
        result['fp32_chunk_size_gap'] = lp_gap(p32,alternative)
    return result
