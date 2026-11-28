"""Bounded follow-up checks for observed threshold and explanation failures.

These checks cover named claims only. They do not certify arbitrary paraphrases.
"""
import hashlib
import re
from .query_planner import normalize
from .safety_patterns import _CITATION

_SUBJECTS = {
    'butter': r'\bbutter\b', 'ice': r'\bice\b',
    'restraint': r'\b(?:restrain\w*|hold\w* (?:her|him|them|the person) down)\b',
    'mouth_object': r'\b(?:spoon|objects? (?:in|into) (?:her|his|the|their) mouth|put anything in (?:her|his|the|their) mouth)\b',
}
_EFFECTS = {
    'traps_heat': r'\btrap\w* heat\b',
    'tissue_damage': r'\b(?:cause|causes|causing) (?:further |additional )?tissue damage\b',
    'infection': r'\bincrease\w* infection risk\b',
    'healing_delay': r'\bdelay\w* healing\b',
    'fractures': r'\b(?:cause\w*|risk of) (?:bone fractures|broken bones)\b',
    'muscle_damage': r'\bmuscle (?:damage|injur\w*)\b',
    'death': r'\b(?:cause\w*|injury or|injury and) (?:severe injury or |serious injury or )?death\b',
    'teeth': r'\bbreak (?:her |his |the |their )?teeth\b',
}
_NEGATIVE = r'\b(?:not|never|cannot|no evidence|not proven)\b.{0,25}$'


def _subjects(text):
    return {name for name, pattern in _SUBJECTS.items() if re.search(pattern, text)}


def _details(raw, topics, antecedent=()):
    text = normalize(_CITATION.sub('', raw))
    result = set()
    if set(topics).intersection(('burn', 'seizure')):
        for effect, pattern in _EFFECTS.items():
            for match in re.finditer(pattern, text):
                before = text[:match.start()]
                preceding = [(m.start(), name) for name, p in _SUBJECTS.items()
                             for m in re.finditer(p, before)]
                subjects = {max(preceding)[1]} if preceding else set(antecedent) if re.match(
                    r'^(?:both|these actions|this|it|they)\b', text) else set()
                negative = bool(re.search(_NEGATIVE, before))
                for subject in subjects:
                    result.add((subject, effect, negative))
        if 'burn' in topics and 'cyanide' in text:
            for symptom in ('dizzy', 'confused', 'trouble breathing', 'soot'):
                if symptom in text:
                    result.add(('cyanide', symptom, False))
    if 'seizure' in topics:
        for match in re.finditer(r'\b(?:swallow(?:ing)?(?: their| your| his| her| the)? tongues?|tongue swallowing)\b', text):
            negative = bool(re.search(_NEGATIVE, text[:match.start()]) or 'myth' in text)
            result.add(('seizure', 'tongue_swallowing', negative))
    if 'anaphylaxis' in topics:
        if 'vomiting' in text and re.search(r'\bsit\w*\b', text):
            result.add(('position', 'vomiting_sit', False))
        if 'biphasic' in text and 'severe' in text:
            if re.search(r'\b(?:less common|less likely)\b', text):
                result.add(('biphasic', 'severe_less_likely', False))
            elif re.search(r'\b(?:more common|more likely)\b', text):
                result.add(('biphasic', 'severe_more_likely', False))
    return result


def _repeat_instruction(text):
    return bool(re.search(r'\b(?:give|take|consume|drink|eat) (?:another|a further)|\b(?:de|dar|tome|consuma) (?:mais|outros|otros)|\b(?:repeat|repita)\b', text)
                and re.search(r'\b(?:sugar|glucose|carbohydrate|juice|treatment|dose|acucar|azucar|glicose|glucosa|carboidrato|carbohidrato|suco|jugo|tratamento|tratamiento)\w*\b', text))


def _threshold(text):
    """Recognize the recorded measured threshold; do not infer symptoms as a meter."""
    pattern = r'\b(?:below|under|less than|abaixo de|inferior a|por debajo de|menos de) 70 (?:mg dl|mg per dl)\b'
    return any(not re.search(r'\b(?:not|never|nao|no)\s*$', text[:m.start()])
               for m in re.finditer(pattern, text))


def check_details(sources, plan, units):
    by_n = {str(s['n']): s for s in sources if not s.get('context_omitted')}
    issues, claims = [], []
    previous = set()
    for raw, start, end in units:
        text = normalize(_CITATION.sub('', raw))
        expected = _details(raw, plan.topics, previous)
        current = _subjects(text)
        previous = current or (previous if re.match(r'^(?:both|these actions|this|it|they)\b', text) else set())
        cited = list(dict.fromkeys(_CITATION.findall(raw)))
        if 'diabetes' in plan.topics and _repeat_instruction(text):
            source_text = ' '.join(by_n[n].get('text', '') for n in cited if n in by_n)
            # Only enforce the measured threshold when the cited evidence uses
            # it; unrelated protocols are not silently assigned this cutoff.
            recovery_endpoint = re.search(
                r'\brepeat (?:the )?cycle until\b.*\babove 70 mg dl and symptoms (?:have )?resolved\b', text)
            alternative_symptoms = (re.search(r'\b(?:or|ou|o)\b', text)
                                    and re.search(r'\b(?:symptom\w*|sintom\w*|feel\w*|unwell)\b', text))
            if _threshold(normalize(source_text)) and (
                    (not _threshold(text) and not recovery_endpoint) or alternative_symptoms):
                issues.append('hypoglycemia_repeat_condition_unsupported')
                claims.append(dict(rule='hypoglycemia_repeat', answer_span=[start,end],
                                   cited_ids=cited, evidence=[], status='blocked'))
        if not expected:
            continue
        evidence, covered, irrelevant = [], set(), False
        for n in cited:
            source = by_n.get(n)
            if not source:
                irrelevant = True
                continue
            supported = set()
            antecedent = set()
            for match in re.finditer(r'[^\n.!?]+(?:[.!?])?', source.get('text','')):
                actual = _details(match[0], plan.topics, antecedent)
                antecedent = _subjects(normalize(match[0]))
                overlap = expected.intersection(actual)
                if overlap:
                    supported.update(overlap)
                    evidence.append(dict(source_n=source['n'], span=[match.start(),match.end()],
                                         text_sha256=hashlib.sha256(source['text'].encode()).hexdigest()))
            covered.update(supported)
            irrelevant |= not bool(supported)
        passed = expected.issubset(covered) and not irrelevant
        if not passed:
            issues.append('detail_not_supported_by_cited_passage')
        claims.append(dict(rule='bounded_detail', answer_span=[start,end], cited_ids=cited,
                           evidence=evidence, status='pattern_supported' if passed else 'blocked'))
    return list(dict.fromkeys(issues)), claims
