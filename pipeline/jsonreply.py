"""Read the JSON object a model replied with, tolerating a markdown code fence or a sentence around it."""
import json


def loads_object(text):
    """The first {...} object in text, or None. Never raises."""
    if not isinstance(text, str):
        return None
    for candidate in (text.strip(), text[text.find('{'):text.rfind('}') + 1] if '{' in text else ''):
        try:
            data = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(data, dict):
            return data
    return None
