"""The single door to every model. Stages ask for a provider and a stage, and never name a model.

LiteLLM normalises Claude, Gemini, OpenAI and Perplexity behind one call. Without a proxy, provider API keys come
from the usual environment variables. With LITELLM_API_BASE (and LITELLM_API_KEY, a budget-limited virtual key) every
call goes to that LiteLLM proxy instead, which holds the provider keys: "anthropic/claude-sonnet-5-5" in models.yaml
is asked for as "claude-sonnet-5-5", so the proxy needs a model_name for each model id used here. The cost cap then
counts the cost the proxy reports for each call. Keys are never read into, logged or stored by this module.
"""
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

import yaml

MODELS_FILE = Path(__file__).with_name('models.yaml')
STAGES = ('search', 'research', 'verify', 'write', 'translate', 'compare')


class BudgetExceeded(RuntimeError):
    """The run reached its cost cap. Callers must stop and keep the previously published content."""


class NoModel(KeyError):
    """No model is configured for this provider and stage."""


@dataclass
class Gateway:
    config: dict
    completion: object = None          # injectable for tests; defaults to litellm.completion
    cost_fn: object = None             # injectable for tests; defaults to litellm.completion_cost
    spent_usd: float = 0.0
    calls: list = field(default_factory=list)
    _lock: object = field(default_factory=threading.Lock, repr=False)  # translate.py calls from several threads

    @classmethod
    def load(cls, path=MODELS_FILE, **kw):
        return cls(config=yaml.safe_load(Path(path).read_text()), **kw)

    @property
    def limits(self):
        return self.config['limits']

    def model_for(self, provider, stage):
        if stage not in STAGES:
            raise ValueError(f'unknown stage {stage!r}')
        try:
            return self.config['providers'][provider][stage]
        except KeyError:
            raise NoModel(f'no {stage} model for provider {provider!r} in models.yaml') from None

    def verifiers_for(self, provider):
        out = self.config.get('verifiers', {}).get(provider, [])
        if provider in out:
            raise ValueError(f'{provider} cannot verify its own dataset')
        return out

    def complete(self, provider, stage, messages, json_mode=False):
        """One model call. Returns the reply text. Raises BudgetExceeded before spending past the cap."""
        return self.complete_raw(provider, stage, messages, json_mode).choices[0].message.content

    def complete_raw(self, provider, stage, messages, json_mode=False, extra=None):
        """Like complete, but returns the whole response (the search stage reads its citations)."""
        if self.spent_usd >= self.limits['max_usd_per_run']:
            raise BudgetExceeded(f'spent ${self.spent_usd:.2f} of ${self.limits["max_usd_per_run"]:.2f}')
        model = self.model_for(provider, stage)
        if self.completion is None:
            import litellm  # imported late so tests and dry runs need no network stack
            self.completion = litellm.completion
            self.cost_fn = self.cost_fn or litellm.completion_cost
        kw = dict(model=model, messages=messages, max_tokens=self.limits.get(f'max_output_tokens_{stage}', self.limits['max_output_tokens']),
                  timeout=self.limits['timeout_seconds'], num_retries=self.limits['retries'])  # no temperature: newer Claude models accept only the default
        kw.update(extra or {})
        if json_mode:
            kw['response_format'] = {'type': 'json_object'}
        if os.environ.get('LITELLM_API_BASE'):
            kw.update(model='litellm_proxy/' + model.split('/', 1)[-1], api_base=os.environ['LITELLM_API_BASE'],
                      api_key=os.environ.get('LITELLM_API_KEY'))
        resp = self.completion(**kw)
        try:
            proxied = (getattr(resp, '_hidden_params', None) or {}).get('response_cost') if 'api_base' in kw else None
            cost = float(proxied if proxied is not None else self.cost_fn(completion_response=resp))
        except Exception:  # an unpriced model must not switch the cap off: count a flat amount per call instead
            cost = float(self.limits['unpriced_call_usd'])
        with self._lock:
            self.spent_usd += cost
        self.calls.append({'provider': provider, 'stage': stage, 'model': model, 'usd': cost})
        return resp
