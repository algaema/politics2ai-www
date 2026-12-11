"""Election configs, read as the site reads them (YAML 1.2): `on` is One Nation's party id, not the boolean true."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


class _Loader(yaml.SafeLoader):
    pass


_Loader.yaml_implicit_resolvers = {k: [(t, r) for t, r in v if t != 'tag:yaml.org,2002:bool']
                                   for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}
_Loader.add_implicit_resolver('tag:yaml.org,2002:bool', re.compile(r'^(?:true|True|TRUE|false|False|FALSE)$'), list('tTfF'))


def load_yaml(text):
    return yaml.load(text, Loader=_Loader)


def election(election_id, root=ROOT):
    return load_yaml((root / 'config/elections' / f'{election_id}.yaml').read_text())
