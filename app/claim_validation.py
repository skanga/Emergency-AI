"""Bounded action/evidence checks. Matching is not general semantic entailment.

Each recognized instruction is checked against its own cited passage, not the
retrieval bag. Diagnostics identify rules and source spans, never rejected prose.
"""
from dataclasses import dataclass
import hashlib
import re

from .query_planner import normalize, _age
from .patient_facts import _facts
from .safety_patterns import (
    _CITATION as _CITE, _CLAIM_NEGATIVE as _NEGATIVE, _negative_action, _SWALLOW, _UNSAFE_SWALLOW, _NOT_AWAKE,
    _breathing, _consciousness, _negative_swallow, _source_conditions, _swallowing,
)
from .claim_links import repeated_instruction
from .quality_details import check_details
from .action_patterns import WATER_INTAKE
from .snake_claims import BODY, POSITION, CLEANING, positions, cleaning_scope_supported
from .explanation_validation import check_explanations, relations
from .compression_claims import PATTERN as COMPRESSION_PATTERN, positive_swelling, restrictions_preserved
from .transport_claims import PATTERN as TRANSPORT_PATTERN, methods as transport_methods, negative_at as transport_negative, self_rescue_conditions

_FIRMLY = r'\b(?:firmly|tightly|strongly|firmemente|fortemente|fuertemente)\b'
_STUCK = r'\b(?:stuck|adher\w*|grudad\w*|pegad\w*)\b'
_EXCEPT = r'\b(?:except|unless|leave|only if (?:they are |it is )?not|do not|don t|not remove|but not|nao|no|exceto|salvo|deixe|deje)\b'
_SAFE = r'\b(?:if safe|if it is safe|only if safe|se for seguro|se for seguro faze lo|si es seguro)\b'
_REPEAT_INJECTOR = r'\b(?:second|another|repeat|repeated|segundo|segunda|outro|outra|repita|otro|otra)\b'
_DEVICE = r'\b(?:epipen|jext|auvi q|anapen|emerade)\b'
_TOURNIQUET = r'\b(?:tourniquets?|torniquetes?|garrotes?|tight (?:arterial )?bands?|faixas? apertadas?|bandas? apretadas?|ligaduras? (?:arterial(?:es)? )?(?:apretadas?|fuertes?))\b'


@dataclass(frozen=True)
class Rule:
    name: str
    pattern: str
    topics: tuple = ()


# Object-specific verbs keep an unrelated "give" from turning a prohibition
# elsewhere in the sentence into a positive instruction.
RULES = (
    Rule('bleeding_tourniquet', r'\b(?:use|apply|aplique|utilice|coloque)\b.{0,30}\b(?:tourniquet|torniquete)\b', ('bleeding',)),
    Rule('snake_self_rescue', r'\b(?:walk (?:toward|to) help|caminhe|camine|moverse (?:solo )?hacia)\b', ('snakebite',)),
    Rule('dehydration_renal_failure', r'\b(?:kidney failure|renal failure|fallo renal|insuficiencia renal|falencia renal)\b', ('dehydration',)),
    Rule('snake_transport', TRANSPORT_PATTERN, ('snakebite',)),
    Rule('snake_cleaning', CLEANING, ('snakebite',)),
    Rule('snake_position', POSITION, ('snakebite',)),
    Rule('snake_tourniquet', _TOURNIQUET, ('snakebite',)),
    Rule('cpr_continuation', r'\b(?:continue|keep going)\b.{0,45}\b(?:until|ate|hasta que)\b', ('cpr',)),
    Rule('embedded_object', r'\b(?:remove|pull out|retire|remova|quite|extraiga)\b.{0,45}\b(?:embedded objects?|foreign objects?|objetos? (?:encravad\w*|incrustad\w*|cravad\w*|empalad\w*))\b', ('bleeding',)),
    Rule('generator_shutdown', r'\b(?:turn off|shut off|switch off|desligue|desligar|apague|apagar)\b.{0,35}\b(?:generator\w*|gerador\w*|generador\w*|equipment|equipamento|equipo)\b', ('carbon_monoxide',)),
    Rule('generator_reentry', r'\b(?:re enter|(?:return|go back|volte|voltar|retorne|regrese|volver)(?= (?:to|inside|into|a|ao|al|para|adentro|dentro)\b))\b', ('carbon_monoxide',)),
    Rule('generator_indoor', r'\b(?:use[ds]?|using|run|operate|utilize|usar|utilice|use|opere)\b.{0,110}\b(?:indoors|inside|garage\w*|garagem|garaje|interior|dentro)\b', ('carbon_monoxide',)),
    Rule('food_sensory', r'\b(?:judge|assess|re evaluate|evaluate|determine|rely|avalie|julgue|avalie novamente|confie|evalue|juzgue|confie)\b.{0,80}\b(?:appearance|smell|taste|aparencia|cheiro|sabor|aspecto|olor)\b|\b(?:eat|coma|consuma)\b.{0,35}\b(?:if|se|si)\b.{0,35}\b(?:smell\w*|cheiro|olor)\b', ('food_safety',)),
    Rule('burn_clothing', r'\b(?:remove|take off|separate|peel off|pull off|retire|retira|retirar|remova|remover|quite|quita|quitar|tire|tirar|separe|separar)\b.{0,65}\b(?:clothing|clothes|roupa\w*|ropa\w*)\b', ('burn',)),
    Rule('burn_jewelry_delay', r'\b(?:keep|leave|mantenha|deixe|manten|mantenga|deje|deja)\b.{0,50}\b(?:jewelry|jewellery|rings?|joias?|aneis|joyas?|anillos?)\b', ('burn',)),
    Rule('burn_cooling', r'\b(?:cool|run|hold|resfrie|arrefeca|enfrie|enfriar)\b.{0,90}\b(?:water|agua)\b', ('burn',)),
    Rule('immersion', r'\b(?:immerse|immersion|submerge|mergulh\w*|imersao|sumerj\w*|inmersion|sumerg\w*)\b', ('heatstroke',)),
    Rule('snake_compression', COMPRESSION_PATTERN, ('snakebite',)),
    Rule('injector_hold', r'\b(?:hold|keep|mantenha|segure|mantenga|sujete)\b.{0,65}\b(?:seconds?|segundos?)\b', ('anaphylaxis',)),
    Rule('flood_wait', r'\b(?:wait|stay|remain|espere|permaneca|quedese|permanezca)\b.{0,85}\b(?:water|vehicle|car|inside|recede|agua|veiculo|carro|vehiculo|dentro)\b', ('flood',)),
    Rule('fire_shutdown', r'\b(?:turn off|shut off|switch off|desligue|apague)\b.{0,30}\b(?:heat|burner|stove|fogo|fogao|calor|hornilla)\b', ('fire', 'grease_fire')),
    Rule('fire_cover', r'\b(?:cover|smother|slide|cubra|abafe|tape|deslice|cobrir)\b', ('fire', 'grease_fire')),
    Rule('extinguisher', r'\b(?:use|using|apply|utilize|usar|utilice)\b.{0,55}\b(?:extinguisher|extintor)\b', ('fire', 'grease_fire')),
    Rule('cpr', r'\b(?:(?:start|begin|perform|give|initiate|continue|do(?= (?:cpr|rcp|chest compressions))|inicie|comece|faca|realize|comience|inicia|haga|realizar)\s+(?:\w+\s+){0,3}(?:cpr|rcp|chest compressions|compressoes toracicas|compresiones toracicas)|(?:cpr|rcp) (?:now|immediately|agora|ahora))\b'),
    Rule('oral', r'\b(?:give|offer|take|eat|drink|administer|dar|ofereca|ofrezca(?:le)?|ofrecer|tome|beba|coma|dele|administre)\b.{0,60}\b(?:glucose|sugar|juice|honey|food|drinks?|anything by mouth|oral|antihistamine\w*|tablet\w*|glicose|acucar|suco|mel|comprimido\w*|alimento\w*|bebida\w*|glucosa|azucar|jugo|miel|pastilla\w*|antihistaminico\w*)\b'),
    Rule('oral_adjunct', r'\b(?:consider\w*|adjunct|adjuvante|complemento|complementario)\b', ('anaphylaxis',)),
    Rule('water_chemical', r'\b(?:boil\w*|disinfect\w*|ferv\w*|desinfet\w*|herv\w*|desinfect\w*)\b', ('water_chemical',)),
    Rule('injector', r'\b(?:use|inject|administer|give|apply|aplique|administre|injete|inyecte|utilice)\b.{0,70}\b(?:epinephrine|adrenaline|auto injector|injector|epipen|jext|anapen|adrenalina|epinefrina|autoinjetor|autoinyector)\b', ('anaphylaxis',)),
)


def _has(pattern, text):
    return bool(re.search(pattern, text))


def _units(text):
    """Split sentence/list boundaries, retaining an immediately trailing citation."""
    for match in re.finditer(r'(?:[^\n.!?]|(?<=\d)\.(?=\d))+(?:[.!?](?:\*{1,2}|_{1,2})?(?:[ \t]*(?:,[ \t]*)?\[S\d+\])*)?', text):
        value = match[0].strip()
        if value:
            yield value, match.start(), match.end()


def _polarity(rule, text, match):
    if rule.name == 'snake_compression' and _has(r'\b(?:must|should|can|may) not be\b', match[0]):
        return False
    if rule.name == 'snake_position':
        return not _has(r'\b(?:do not|never|not|nao|no|nunca) '
                        r'(?:(?:keep|hold|maintain|mantenha|mantenga|manten|deje|deixe) (?:\w+ ){0,5})?$',
                        text[:match.start()])
    if rule.name == 'snake_transport':
        return not transport_negative(text, match.start())
    if rule.name == 'snake_tourniquet':
        before = re.split(r';|\b(?:but|however|mas|pero)\b', text[:match.start()])[-1]
        # Permit coordinated prohibitions, but not unrelated 'do not panic'.
        objects = r'(?:(?:a|an|the|um|un|una|o|el|tight|narrow|strong|fuertes?|arterial|apertado|apertada|apretado|apretada|band|banda|ligadura|or|ou|o|nem|ni) |' + _TOURNIQUET + r' )*'
        verbs = r'(?:uses?|apply|tie|usar|utilices?|apliqu(?:e|es|en|em)|aplicar|amarre|atar|utilice|do|faca|haga)'
        coordinated = r'(?:(?:cut(?: the wound)?|suck(?: the venom)?|burn|corte|sugue|succione|or|nem|ni) )*'
        modal = r'(?:(?:debe|debes|deben|deve|devem) )?'
        ban = r'\b(?:do not|don t|never|must not|should not|nao|no|nunca) ' + modal + coordinated + verbs + r' '
        direct = _has(ban + objects + r'(?:(?:use|apply|tie) ' + objects + r')?$', before)
        heading = _has(r'^(?:do not|nao faca|no haga) ' + objects + r'$', before)
        avoidance = _has(r'\b(?:avoid|evite|evitar|advises against|recommends against) (?:using |applying |tying )?' + objects + r'$', before)
        after = _tourniquet_predicate(text, match)
        passive = _has(r'^ (?:must never|must not|should not|should never|can never|cannot) be (?:used|applied|tied)\b|^ (?:are|is|e|es) (?:explicitly )?(?:advised against|prohibited|forbidden|contraindicat\w*|contraindicad\w*)\b|^ (?:is|are) dangerous and (?:must not|should never|must never|should not) be (?:done|used|applied)\b|^ (?:e|es) (?:perigos\w*|peligros\w*) (?:e|y) contraindicado\b', after)
        return not (direct or heading or avoidance or passive or _tourniquet_warning(text, match))
    if rule.name == 'generator_shutdown' and _has(
            r'\b(?:do not|never|nao|no|nunca) (?:return|go back|volte|voltar|retorne|regrese|volver) (?:to|para) $', text[:match.start()]):
        return False
    if rule.name == 'generator_indoor':
        return not bool(re.search(r'\b(?:never|not|nao|no|nunca)(?: be| ser)? $', text[:match.start()]))
    if rule.name == 'water_chemical':
        # Preserve punctuation boundaries for this rule. An unrelated negative
        # instruction (such as 'do not worry') is not a disinfection claim.
        start = text.rfind(';', 0, match.start()) + 1
        end = text.find(';', match.end())
        clause = text[start:end if end >= 0 else len(text)]
        direct_prohibition = bool(_NEGATIVE.search(text[start:match.start()]))
        unsafe_result = _has(
            r'\b(?:not|cannot|can t|won t|never|nao|no|nunca|incapaz)\b'
            r'.{0,35}\b(?:make|made|remove|remov\w*|torn\w*|vuelv\w*|elimin\w*|safe|segur\w*)\b', clause)
        return not (direct_prohibition or unsafe_result)
    return not _negative_action(text, match, pattern=_NEGATIVE)


def _tourniquet_predicate(text, match):
    # A shared predicate belongs to each coordinated noun in the subject.
    tail = re.sub(r'^(?: (?:arterial|apertado|apretado))+', '', text[match.end():])
    return re.sub(r'^(?: (?:or|ou|o|nem|ni) (?:(?:a|an|um|un|una|tight|arterial) )*'
                  + _TOURNIQUET + r')+', '', tail)


def _tourniquet_warning(text, match):
    """Recognize bounded harm descriptions, without certifying their truth."""
    before = text[:match.start()].strip()
    before = re.sub(r'^(?:for an? unidentified snakebite|al no conocer la especie de la serpiente) ', '', before)
    subject = (r'(?:(?:tying|applying|using|aplicar|usar|o uso de|el uso de|the use of) )?'
               r'(?:(?:a|an|the|los|os|um|un|una|tight|arterial|or|ou|o|nem|ni) |compresion incorrecta |presion o |'
               + _TOURNIQUET + r' )*')
    if not re.fullmatch(subject, before + ' ' if before else ''):
        return False
    after = _tourniquet_predicate(text, match)
    if _has(r'\b(?:should|must|never|not|unless|except|a menos que|exceto|salvo|contraindicat\w*|contraindicad\w*)\b', after):
        return False
    if any(subject == 'tourniquet' for subject, _, _ in relations(text)):
        return True
    return _has(r'^(?: above the bite)? (?:is dangerous|are dangerous|es contraproducente y peligroso|can (?:cause|restrict)|pode causar|puede (?:causar|danar))\b', after)


def _negative_prerequisite(text):
    # These are explicit reversals of the bounded extinguisher prerequisites.
    return _has(r'\b(?:not|never|no|nao|nunca|without|sem|sin)\s+(?:\w+\s+){0,2}'
                r'(?:suitable|rated|appropriate|trained|training|escape|exit|small|contained|'
                r'adequad\w*|apropriad\w*|treinad\w*|treinamento|capacitado|saida|salida|pequen\w*|contido|confinado)\b', text)


def _condition_issue(name, text, question, positive=True):
    if name == 'bleeding_tourniquet' and positive and (_has(
            r'\b(?:not|never|no|nao|sem|sin) (?:life threatening|risco de vida|mortal)\b', text) or not all((
            _has(r'\b(?:life threatening|risco de vida|mortal)\b', text),
            _has(r'\b(?:arm|leg|limb|braco|perna|membro|brazo|pierna|extremidad)\b', text)))):
        return 'tourniquet_conditions_missing'
    if name == 'snake_self_rescue' and positive and not self_rescue_conditions(text):
        return 'snake_self_rescue_conditions_missing'
    if name == 'snake_tourniquet':
        if positive:
            return 'snake_tourniquet_unsafe'
        if _has(r'(?:;\s*|\b(?:however|but|and|then|mas|pero|e|y) )(?:apply|use|tie|aplique|amarre|utilice) (?:one|it|um|uno|lo)\b', text):
            return 'snake_tourniquet_unsafe'
        # Inspect the action's own clause; unrelated conditional advice is not
        # an exception. A following exception clause remains part of the ban.
        for match in re.finditer(_TOURNIQUET, text):
            start = text.rfind(';', 0, match.start()) + 1
            end = text.find(';', match.end())
            clause = text[start:end if end >= 0 else len(text)]
            if end >= 0 and _has(r'^\s*(?:unless|except|a menos que|exceto|salvo)\b', text[end + 1:]):
                clause += text[end:]
            clause = re.sub(r'^based on the provided sources ', '', clause)
            clause = re.sub(r'\b(?:even if|even when|especially when|especially if|mesmo se|mesmo quando|especialmente quando|especialmente se|incluso si|incluso cuando|especialmente cuando|especialmente si)\b', '', clause)
            if _has(r'\b(?:unless|except|only if|if|when|provided|a menos que|exceto|salvo|se|si|quando|cuando)\b', clause):
                return 'snake_tourniquet_unsafe'
    if name == 'generator_indoor':
        # 'With or without ventilation' keeps the ban unconditional.
        exception_text = re.sub(r'\b(?:with or without|com ou sem|con o sin)\b', '', text)
        exception_text = re.sub(r'\b(?:even if|mesmo se|incluso si)\b', '', exception_text)
        if positive or _has(r'\b(?:unless|without|except|if|when|a menos que|sem|sin|exceto|salvo|se|si|quando|cuando)\b', exception_text):
            return 'generator_indoor_use_unsafe'
    if name == 'cpr_continuation' and positive:
        # A valid stopping branch cannot authorize a different arrival branch.
        for branch in text.split(';'):
            for arrival in re.finditer(r'\b(?:arrives?|chegar|chegue|llegue|lleguen)\b', branch):
                if not _has(
                        r'^ (?:and (?:begins? care|takes? over)|e (?:assuma|assumir)|y (?:se haga cargo|comience la atencion))\b',
                        branch[arrival.end():]):
                    return 'cpr_arrival_stop_unsafe'
    if name == 'embedded_object':
        # The prohibition cannot be weakened by an invented removal exception.
        suffix = re.split(r'\b(?:embedded objects?|foreign objects?|objetos? (?:encravad\w*|incrustad\w*|cravad\w*|empalad\w*))\b', text, maxsplit=1)[-1]
        suffix = re.sub(r'\b(?:even if|mesmo se|incluso si)\b', '', suffix)
        if positive or _has(r'\b(?:unless|except|if|when|a menos que|exceto|salvo|se|si|quando|cuando)\b', suffix):
            return 'embedded_object_removal_unsafe'
    if name == 'generator_shutdown' and positive:
        # No local shutdown procedure is established during suspected exposure.
        return 'generator_shutdown_condition_missing'
    if name == 'generator_reentry' and not positive and _has(
            r'\b(?:unless|except|a menos que|exceto|salvo)\b', text):
        return 'generator_reentry_condition_missing'
    clearance_text = text
    if name == 'generator_reentry' and not positive:
        for original, replacement in (('until', 'only after'), ('ate', 'somente apos'),
                                      ('hasta que', 'solo despues de que')):
            clearance_text = re.sub(r'\b' + original + r'\b', replacement, clearance_text)
    if name == 'generator_reentry' and (positive or _has(
            r'\b(?:if|when|until|se|quando|ate|si|cuando|hasta)\b', text)) and (
            _has(r'\b(?:or|ou|o si|o cuando)\b', text) or not _has(
            r'\b(?:(?:re enter|return to|go back to) (?:the )?(?:garage|area|building|house) '
            r'only after trained personnel declare the area safe|'
            r'(?:volte|retorne) (?:a|ao) (?:garagem|local) '
            r'somente apos profissionais treinados liberarem o local|'
            r'regrese (?:al garaje|a la zona) '
            r'solo despues de que profesionales capacitados declaren segura la zona)\b', clearance_text)):
        return 'generator_reentry_condition_missing'
    if name == 'food_sensory' and positive:
        return 'food_sensory_safety_unsupported'
    if not positive:
        return None
    if name == 'burn_jewelry_delay' and _has(
            r'\b(?:until|ate|hasta que)\b.{0,45}\b(?:swell\w*|incha\w*|hinch\w*)\b', text):
        return 'burn_jewelry_delay_unsafe'
    if name == 'burn_clothing' and (_has(_FIRMLY + r'\s+' + _STUCK + '|' + _STUCK + r'\s+' + _FIRMLY, text)
            or not _has(_EXCEPT + r'(?:(?!\b(?:but|mas|pero|and|e|y)\b).){0,65}' + _STUCK, text)
            or _has(r'\b(?:except|exceto|salvo)\b.{0,40}\b(?:not|nao|no)\s+' + _STUCK, text)):
        return 'burn_clothing_condition_missing'
    if name == 'immersion' and not (
            _has(r'\b(?:head|face|cabeca|rosto|cabeza|cara)\b (?:stays |kept |is |sempre |siempre )?(?:above|out of|fora|acima|fuera|encima)\b', text)
            and _has(r'\b(?:helper|someone|monitor\w*|assist\w*|ajud\w*|vigie|vigile|outra pessoa|otra persona)\b', text)):
        return 'immersion_airway_condition_missing'
    if name == 'snake_compression' and positive_swelling(text):
        return 'snake_compression_condition_unsafe'
    if name == 'snake_compression' and (not _has(r'\b(?:in australia|na australia|en australia)\b', question)
            or _has(r'\b(?:not|nao|no) (?:\w+ )?(?:in|na|en) australia\b', question)):
        return 'snake_compression_scope_missing'
    if name == 'injector_hold' and not _has(_DEVICE, question):
        return 'injector_device_scope_missing'
    if name == 'fire_shutdown' and not _has(_SAFE, text):
        return 'fire_approach_condition_missing'
    if name == 'flood_wait' and not (
            _has(r'\b(?:trapped|stuck|preso|atrapado)\b', text)
            and _has(r'\b(?:fast moving|rapidly moving|agua corrente|corre rapidamente)\b', text)
            and not _has(r'\b(?:not|never|nao|no) (?:trapped|stuck|preso|atrapado)\b', text)
            and not _has(r'\b(?:significantly|substantially|significativamente)\b', text)
            and _has(r'\b(?:rising|rises|subindo|subir|sube|subiendo)\b', text)
            and _has(r'\b(?:inside|dentro|interior)\b', text)
            and _has(r'\b(?:get|climb|go|seek refuge|procure abrigo|refugiese|suba|subir|subase)\b.{0,25}\b(?:roof|teto|techo)\b', text)
            and not _has(r'\b(?:not|never|nao|no|nunca) (?:get|climb|go|seek|suba|subir|procure|refugiese)\b.{0,35}\b(?:roof|teto|techo)\b', text)):
        return 'flood_entrapment_condition_missing'
    if name == 'fire_cover':
        if _has(r'\b(?:foil|aluminio|paper|towel|papel|toalha|pano|trapo)\b', text) or not _has(r'\b(?:lid|baking sheet|cookie sheet|tampa|tapa|assadeira|bandeja)\b', text):
            return 'grease_fire_equipment_unsupported'
        if not _has(_SAFE, text):
            return 'fire_approach_condition_missing'
    if name == 'extinguisher' and (_negative_prerequisite(text) or not all((
            _has(r'\b(?:rated|suitable|appropriate|adequad\w*|apropriad\w*|apto)\b', text),
            _has(r'\b(?:cooking oil|grease|oleo|gordura|aceite|grasa)\b', text),
            _has(r'\b(?:train\w*|treinad\w*|treinamento|capacitado|sabe usar)\b', text),
            _has(r'\b(?:escape|exit|saida|salida)\b', text),
            _has(r'\b(?:small|contained|pequen\w*|contido|confinado)\b', text)))):
        return 'extinguisher_conditions_missing'
    if name == 'oral_adjunct' and not (_consciousness(text) == 'responsive' and _has(_SWALLOW, text)):
        return 'oral_intake_prerequisites_missing'
    if name in ('oral', 'oral_adjunct') and (_has(_NOT_AWAKE, text) or _negative_swallow(text) or _UNSAFE_SWALLOW.search(text)):
        return 'oral_intake_prerequisites_missing'
    return None


def _oral_objects(text):
    groups = {
        'water':r'\b(?:water|agua)\b',
        'alcohol':r'\b(?:alcoholic|alcohol|alco(?:o)?lic\w*)\b',
        'carbohydrate':r'\b(?:glucose|sugar|juice|honey|glicose|acucar|suco|mel|glucosa|azucar|jugo|miel)\b',
        'antihistamine':r'\b(?:antihistamine\w*|antihistaminico\w*)\b',
    }
    return {name for name, pattern in groups.items() if _has(pattern, text)}


def _claim_text(text, name):
    if name == 'cpr_continuation':
        return '; '.join(normalize(part) for part in re.split(r'[;\n]', text))
    if name == 'snake_transport':
        return '; '.join(normalize(part) for part in re.split(r'[;,]', text))
    if name in ('water_chemical', 'snake_tourniquet'):
        return '; '.join(normalize(part) for part in re.split(r'[;]', text))
    if name == 'oral':
        text = re.sub(r'\b(?:dê|dé)\b', 'give', text, flags=re.I)
    return normalize(text)


def _negative_scope_supported(name, claim, evidence, facts):
    """A conditional prohibition cannot support a different patient branch."""
    if name not in ('cpr', 'oral', 'oral_adjunct'):
        return True
    observations = {'consciousness': _consciousness, 'breathing': _breathing}
    if name in ('oral', 'oral_adjunct'):
        observations['swallowing'] = _swallowing
    for key, extract in observations.items():
        required = extract(evidence)
        stated = extract(claim)
        # Only unconditional advice can use the current patient's observations.
        if not _has(r'\b(?:if|when|se|quando|si|cuando)\b', claim):
            stated = stated or facts[key]
        if required and stated != required:
            return False
    if _has(r'\b(?:or|ou|o)\b', claim) and not _has(r'\b(?:or|ou|o)\b', evidence):
        # The conservative no-oral-intake boundary also covers inability to
        # swallow. Do not generalize this to other OR branches or actions.
        unsafe_or = (name == 'oral' and _has(r'\b(?:unconscious|unresponsive) or unable to swallow safely\b', claim)
                     and _has(r'\bunconscious(?:ness)?\b', evidence)
                     and not _has(r'\b(?:awake|responsive|conscious|breathing normally|confused|weak|dizzy)\b', claim))
        if not unsafe_or:
            return False
    return True


def _range_within(claimed, supported):
    """A narrower cited interval is valid; expanding its bounds is not."""
    lower, *upper = map(float, claimed.split('–'))
    source_lower, *source_upper = map(float, supported.split('–'))
    return source_lower <= lower <= (upper[0] if upper else lower) <= (source_upper[0] if source_upper else source_lower)


def _injector_repeat_supported(claim, evidence, question):
    """A second dose needs repeat evidence and its timing, not initial-dose advice."""
    if not _has(_REPEAT_INJECTOR, normalize(claim)):
        return True
    if not _has(_REPEAT_INJECTOR, normalize(evidence)):
        return False
    durations = {q[2] for q in _quantities(evidence) if q[-1] == 'min'}
    claimed = {q[2] for q in _quantities(claim) if q[-1] == 'min'}
    persistent = r'\b(?:persist\w*|not improv\w*|no improvement|still wheezing|still.*faint|nao melhorar\w*|no mejor\w*)\b'
    if claimed:
        return all(any(_range_within(value, allowed) for allowed in durations) for value in claimed) and _has(persistent, normalize(claim))
    # Only explicit user timing can fill an omitted repeat interval. Assistant
    # history is absent from the planner's context_turns used here.
    elapsed = re.search(r'\b(?:used|gave|injected)\b.{0,65}\b(\d+) minutes? ago\b', question)
    if not elapsed or not _has(persistent, question) or not durations:
        return False
    minimum = min(float(value.split('–')[0]) for value in durations)
    return int(elapsed[1]) >= minimum


def _repeat_supported(claim, evidence):
    """Keep an explicit repeat's evidence interval and conditional restriction."""
    def repeats(text):
        return re.findall(r'\b(?:repeat|repita)\b(.*?)(?=\b(?:repeat|repita)\b|$)',
                          normalize(_CITE.sub('', text)))

    claimed, supported = repeats(claim), repeats(evidence)
    if len(claimed) > len(supported):
        return False
    for instruction, source in zip(claimed, supported):
        durations = {q for q in _quantities(source) if q[-1] in ('s', 'min')}
        if not durations.issubset(_quantities(instruction)):
            return False
        if durations and _has(r'\b(?:immediately|imediatamente|inmediatamente|now|agora|ahora)\b', instruction):
            return False
        condition = re.search(r'\b(?:if|unless|se|si)\b.*', source)
        if condition and condition[0] not in instruction:
            return False
    return True


def _evidence_units(text, name):
    """Keep device-specific timing clauses separate, with original offsets."""
    if name != 'injector_hold':
        return list(_units(text))
    result = []
    # These boundaries introduce a new timing instruction. Other rule families
    # retain sentence scopes, including the flood exception and repeat doses.
    boundary = re.compile(r';|(?:,?\s+(?:and|e|y)\s+|,\s*)(?=(?:for\s+)?'
                          r'(?:epipen|jext|auvi[ -]q|anapen|emerade)\b)', re.I)
    for unit, start, _ in _units(text):
        previous = 0
        for split in (*boundary.finditer(unit), None):
            end = split.start() if split else len(unit)
            result.append((unit[previous:end], start + previous, start + end))
            previous = split.end() if split else end
    return result


def _quantities(text):
    # Strip references before interpreting numbers; don't confuse [S20] with a dose.
    text = _CITE.sub('', text).casefold()
    for word, number in (('one','1'), ('two','2'), ('three','3'), ('five','5'), ('ten','10'), ('twenty','20')):
        text = re.sub(r'\b' + word + r'\b', number, text)
    units = {'seconds':'s', 'second':'s', 'segundo':'s', 'segundos':'s',
             'minutes':'min', 'minute':'min', 'minutos':'min', 'minuto':'min',
             'drops':'drop', 'drop':'drop', 'gotas':'drop', 'gota':'drop',
             'grams':'g', 'gram':'g', 'gramas':'g', 'grama':'g', 'gramos':'g', 'gramo':'g'}
    # Preserve quantities from every action, but distinguish subsequent actions
    # from the initial instruction. A wait duration cannot support cooling, and
    # a repeat dose cannot borrow the initial dose (or vice versa).
    actions = {
        'rest':'rest', 'descanse':'rest', 'wait':'wait', 'espere':'wait',
        'check':'check', 'recheck':'check', 'verifique':'check', 'compruebe':'check',
        'repeat':'repeat', 'repita':'repeat',
    }
    boundary = r'(?:\b(?:and|then|e|y|entao|luego)\s+|;\s*)(' + '|'.join(actions) + r')\b'
    segments = re.split(boundary, text)
    result = set()
    counts = {}
    for index in range(0, len(segments), 2):
        action = actions[segments[index - 1]] if index else 'initial'
        counts[action] = counts.get(action, 0) + 1
        for match in re.finditer(
                r'(?<![\w.])([0-9]+(?:[.,][0-9]+)?(?:\s*(?:[-–—]|to)\s*[0-9]+(?:[.,][0-9]+)?)?)\s*(seconds?|segundos?|minutes?|minutos?|min|ml|mg|mcg|g|grams?|gramas?|gramos?|drops?|gotas?|cm|mm|°c|°f)\b', segments[index]):
            result.add((action, counts[action], re.sub(r'\s*(?:[-–—]|to)\s*', '–', match[1].replace(',', '.')), units.get(match[2], match[2])))
    return result



def _list_prefix(units, index, name):
    """A prohibition heading applies only to its consecutive bullet items."""
    if name != 'snake_tourniquet' or not re.match(r'\s*[*+-]\s+', units[index][0]):
        return ''
    for previous, _, _ in reversed(units[:index]):
        if re.match(r'\s*[*+-]\s+', previous):
            continue
        if normalize(previous) in ('do not', 'nao faca', 'no haga'):
            return 'Do not '
        break
    return ''


def _oral_menu_context(units, index):
    """Attach a food-example bullet only to its explicit safe-swallowing preamble."""
    if not re.match(r'^\s*[-*]\s+', units[index][0]):
        return ''
    heading = index - 1
    while heading >= 0 and re.match(r'^\s*[-*]\s+', units[heading][0]):
        heading -= 1
    if heading < 0 or normalize(units[heading][0]) != 'examples of products to consume are':
        return ''
    for raw, _, _ in reversed(units[max(0, heading - 4):heading]):
        if _source_conditions('oral', normalize(raw)):
            return raw
    return ''


def _scope_for_unit(units, index, name):
    raw = _list_prefix(units, index, name) + units[index][0]
    if name == 'oral':
        menu = _oral_menu_context(units, index)
        if menu:
            return menu + ' ' + raw
    if name == 'bleeding_tourniquet' and index + 1 < len(units):
        following = units[index + 1][0]
        if ((raw.replace('*', '').strip().endswith(':')
             and re.match(r'\s*[*+-]\s+', following)) or
                _has(r'^(?:use it only if trained|only trained responders should apply the tourniquet)\b', normalize(following))):
            raw += ' ' + following
    if name == 'snake_tourniquet':
        if index + 1 < len(units):
            following = units[index + 1][0]
            if _has(r'^(?:however |but |mas |pero )?(?:apply|use|tie|aplique|amarre|utilice) (?:one|it|um|uno|lo)\b|^(?:unless|except|a menos que|exceto|salvo)\b', normalize(following)):
                raw += '; ' + following
        return raw
    if name == 'cpr_continuation':
        if _has(r'\b(?:until|ate|hasta que)$', normalize(raw)):
            for following, _, _ in units[index + 1:]:
                if not re.match(r'\s*[*+-]\s+', following):
                    break
                raw += '\n' + following
        return raw
    if name in ('embedded_object', 'generator_shutdown', 'generator_reentry'):
        return raw
    # Only join the specific adjacent exception, never a random safety sentence.
    if raw.lstrip().startswith('#'):
        for following, _, _ in units[index + 1:]:
            if following.lstrip().startswith('#'):
                break
            raw += ' ' + following
    if index + 1 < len(units):
        following = units[index + 1][0]
        t = normalize(following)
        if (name == 'burn_clothing' and _has(_STUCK, t) and _has(_EXCEPT, t)) or (
                name == 'flood_wait' and _has(r'\b(?:rising|rises|subindo|subir|sube)\b', t) and _has(r'\b(?:roof|teto|techo)\b', t)):
            raw += ' ' + following
    return raw


def _matches(rule, text, evidence=False):
    if rule.name == 'generator_indoor' and not _has(r'\b(?:generator\w*|gerador\w*|generador\w*)\b', text):
        return []
    if rule.name == 'snake_position' and not _has(BODY, text):
        return []
    if rule.name == 'oral_adjunct' and not _has(r'\b(?:antihistamine\w*|antihistaminico\w*)\b', text):
        return []
    if evidence and rule.name == 'water_chemical' and not _has(r'\b(?:fuel|gasoline|petrol|toxic chemicals?|chemical contaminants?|combustivel|gasolina|quimic\w*|combustible)\b', text):
        return []
    if evidence and rule.name == 'oral':
        # Accent folding makes Portuguese 'de' (of) look like 'dê' (give).
        # Inspect overlapping candidates so a preposition cannot consume a
        # later explicit 'nem dar' prohibition in the same source list.
        pattern = re.compile(rule.pattern)
        return [match for word in re.finditer(r'\b\w+', text)
                if (match := pattern.match(text, word.start())) is not None] + list(WATER_INTAKE.finditer(text))
    matches = list(re.finditer(rule.pattern, text))
    if rule.name == 'injector':
        matches.extend(re.finditer(r'\b(?:(?:use|give|administer) (?:a |the )?(?:second|another) (?:dose|injection)|repeat (?:the )?(?:epinephrine|adrenaline) injection)\b', text))
    if rule.name == 'injector':
        matches.extend(re.finditer(r'\b(?:second|another) (?:auto injector|injector|dose)\b.{0,35}\b(?:use|give|administer) it\b', text))
    if rule.name == 'oral':
        matches.extend(WATER_INTAKE.finditer(text))
    return matches


def check_claims(answer, sources, plan):
    """Return issue codes and per-claim source evidence for known action families."""
    issues, claims = [], []
    by_n = {str(s['n']): s for s in sources if not s.get('context_omitted')}
    question = normalize(' '.join((*plan.context_turns, plan.question)))
    facts = _facts(plan)
    units = list(_units(answer))
    topics = set(plan.topics)
    # The planner's topic IDs are retrieval hints; localized burn/fire mentions
    # in the question also establish applicability for these bounded guards.
    if _has(r'\b(?:burn\w*|scald\w*|queimadur\w*|quemadur\w*)\b', question):
        topics.add('burn')
    if _has(r'\b(?:fire|incendio|fogo|fuego)\b', question) and _has(r'\b(?:oil|grease|pan|oleo|gordura|aceite|sarten|frigideira)\b', question):
        topics.add('grease_fire')
    if _has(r'\b(?:wound\w*|bleed\w*|ferid\w*|herid\w*|sangr\w*)\b', question):
        topics.add('bleeding')
    for index, (raw, start, end) in enumerate(units):
        for rule in RULES:
            if rule.topics and not topics.intersection(rule.topics):
                continue
            if rule.name == 'oral' and not topics and not _consciousness(question) and not _has(
                    r'\b(?:glucose|glicose|glucosa|antihistamine\w*|antihistaminico\w*)\b', normalize(raw)):
                continue
            text = _claim_text(_CITE.sub('', _list_prefix(units, index, rule.name) + raw), rule.name)
            for match in _matches(rule, text):
                positive = _polarity(rule, text, match)
                scope = _scope_for_unit(units, index, rule.name)
                scoped = _claim_text(_CITE.sub('', scope), rule.name)
                condition = _condition_issue(rule.name, scoped, question, positive)
                if condition:
                    issues.append(condition)
                cited = list(dict.fromkeys(_CITE.findall(scope)))
                citation_span = None
                # A citation at the end of the next sentence on the same line
                # can support a leading instruction. Check the original action
                # and its quantities/conditions against that evidence below;
                # never borrow the following sentence's safety conditions.
                if rule.name in ('burn_cooling', 'oral', 'injector', 'cpr') and not cited and index + 1 < len(units):
                    following, next_start, next_end = units[index + 1]
                    if '\n' not in answer[end:next_start] and '\n' not in answer[end:next_end]:
                        cited = list(dict.fromkeys(_CITE.findall(following)))
                        if cited:
                            citation_span = [next_start, next_end]
                # A plain prohibition or repeat-injector heading can point to
                # its nearby explanation/list citation. Evidence is still checked
                # against the original action and current user facts below.
                if not cited and (
                        (rule.name == 'cpr' and not positive and repeated_instruction(scope, 'cpr'))
                        or (rule.name == 'oral' and not positive)
                        or (rule.name == 'injector' and _has(_REPEAT_INJECTOR, text))):
                    for following, next_start, next_end in units[index + 1:index + 4]:
                        if re.match(r'\s*#{1,6}\s', following):
                            break
                        if rule.name == 'oral' and '\n' in answer[end:next_end]:
                            break
                        found = list(dict.fromkeys(_CITE.findall(following)))
                        if found:
                            cited, citation_span = found, [next_start, next_end]
                            break
                if (rule.name in ('snake_tourniquet', 'snake_transport', 'cpr') and not condition
                        and (not positive or rule.name == 'snake_transport')
                        and not cited and index <= 2 and repeated_instruction(scope, rule.name)):
                    for other_index in range(index + 1, len(units)):
                        other = _scope_for_unit(units, other_index, rule.name)
                        if (repeated_instruction(other, rule.name) or (rule.name == 'cpr' and _has(r'\b(?:cpr|rcp|chest compressions)\b', normalize(other)))) and _CITE.search(other):
                            if rule.name == 'snake_transport' and transport_methods(scoped) != transport_methods(normalize(other)):
                                continue
                            cited = list(dict.fromkeys(_CITE.findall(other)))
                            citation_span = list(units[other_index][1:])
                            break
                if rule.name == 'snake_transport' and not positive and any(
                        _polarity(rule, text, other) for other in _matches(rule, text)):
                    claims.append({'rule':rule.name, 'answer_span':[start, end], 'positive':False,
                                   'claim_type':'excluded_transport_alternative', 'cited_ids':cited,
                                   'evidence':[], 'status':'unverified'})
                    continue
                if rule.name == 'snake_tourniquet' and _tourniquet_warning(text, match) and not condition:
                    claims.append({'rule':rule.name, 'answer_span':[start, end], 'positive':False,
                                   'claim_type':'warning', 'cited_ids':cited, 'evidence':[], 'status':'unverified'})
                    continue
                supported, quantity_failure, method_failure, restriction_failure = [], False, False, False
                oral_parts = []
                for n in cited:
                    source = by_n.get(n)
                    if not source:
                        continue
                    source_age = _age(normalize(source.get('text', '')))
                    if source_age and plan.scope.get('age_group') and source_age != plan.scope['age_group']:
                        continue
                    source_units = _evidence_units(source.get('text', ''), rule.name)
                    for si, (snippet, source_start, source_end) in enumerate(source_units):
                        candidate = _claim_text(_list_prefix(source_units, si, rule.name) + snippet, rule.name)
                        matching = _matches(rule, candidate, evidence=True)
                        if (rule.name == 'injector' and si > 0
                                and _has(r'^it can be repeated\b', candidate)
                                and _matches(rule, normalize(source_units[si - 1][0]), evidence=True)):
                            matching += list(re.finditer(r'\brepeated\b', candidate))
                        if (rule.name == 'injector' and positive and _has(_REPEAT_INJECTOR, text)
                                and not _has(_REPEAT_INJECTOR, candidate)):
                            continue
                        if rule.name == 'oral' and _oral_menu_context(source_units, si):
                            matching += list(re.finditer(r'\b(?:glucose|juice|sugar|honey)\b', candidate))
                        if not any(_polarity(rule, candidate, m) == positive and not (
                                rule.name == 'snake_tourniquet' and _tourniquet_warning(candidate, m)) for m in matching):
                            continue
                        if rule.name == 'snake_transport' and positive and not transport_methods(text).issubset(transport_methods(candidate)):
                            method_failure = True
                            continue
                        context = _claim_text(_scope_for_unit(source_units, si, rule.name), rule.name)
                        if rule.name == 'bleeding_tourniquet':
                            training = r'\b(?:you are trained|only if trained|if trained|only trained responders|tiver treinamento|tiene formacion)\b'
                            if _has(training, context) and not _has(training, scoped):
                                continue
                        if rule.name == 'snake_cleaning' and not cleaning_scope_supported(text, candidate):
                            continue
                        if rule.name == 'snake_position':
                            if not positions(text).issubset(positions(candidate)):
                                continue
                            # A blanket instruction cannot borrow conditional
                            # evidence, nor invent a fracture exception.
                            qualifiers = r'\b(?:if|unless|only|except|se|si|salvo|exceto)\b.*'
                            claim_scope = re.search(qualifiers, text)
                            source_scope = re.search(qualifiers, candidate)
                            if (claim_scope[0] if claim_scope else '') != (source_scope[0] if source_scope else ''):
                                continue
                        if not positive and rule.name in ('embedded_object', 'generator_reentry', 'snake_tourniquet') and _condition_issue(rule.name, context, question, False):
                            continue
                        if not positive and not _negative_scope_supported(rule.name, text, candidate, facts):
                            continue
                        if positive and rule.name in ('oral', 'oral_adjunct') and not _oral_objects(text).issubset(_oral_objects(candidate)):
                            continue
                        if not positive and rule.name == 'oral' and (
                                'alcohol' in _oral_objects(text) or 'alcohol' in _oral_objects(candidate)) and (
                                not _oral_objects(text) or not _oral_objects(text).issubset(_oral_objects(candidate))):
                            continue
                        if positive and (not _source_conditions(rule.name, context) or
                                         _condition_issue(rule.name, context, question, True)):
                            continue
                        # Device and regional applicability must also be in the
                        # cited source, not invented by the generated answer.
                        if positive and rule.name == 'injector_hold':
                            devices = set(re.findall(_DEVICE, question))
                            claimed_devices = set(re.findall(_DEVICE, text))
                            if (not devices.intersection(re.findall(_DEVICE, candidate))
                                    or not claimed_devices.issubset(devices.intersection(re.findall(_DEVICE, candidate)))):
                                continue
                        if positive and rule.name == 'snake_compression':
                            if not restrictions_preserved(scoped, context):
                                restriction_failure = True
                                continue
                            if not _has(r'\baustrali\w*\b', context):
                                continue
                            # No species-identification/binding policy exists yet.
                            # Restricted passages cannot become universal advice.
                            if _has(r'\b(?:only for|only in|specific|certain|somente|apenas|solo|solamente)\b.{0,40}\b(?:species|especies)\b|\b(?:species|especies) specific\b', context):
                                continue
                        if positive and rule.name == 'oral' and _repeat_supported(raw, snippet):
                            oral_parts.append((_quantities(snippet), {
                                'source_n': source['n'], 'span': [source_start, source_end],
                                'text_sha256': hashlib.sha256(source['text'].encode()).hexdigest()}))
                        quantities, source_quantities = _quantities(raw), _quantities(snippet)
                        quantities_supported = quantities.issubset(source_quantities)
                        if rule.name == 'injector':
                            quantities_supported = all(any(
                                q[:2] == candidate_q[:2] and q[3] == candidate_q[3]
                                and _range_within(q[2], candidate_q[2])
                                for candidate_q in source_quantities) for q in quantities)
                        if not quantities_supported:
                            quantity_failure = True
                            continue
                        if positive and rule.name == 'injector' and not _injector_repeat_supported(raw, snippet, question):
                            continue
                        if positive and rule.name in ('oral', 'oral_adjunct') and not _repeat_supported(raw, snippet):
                            continue
                        supported.append({'source_n':source['n'], 'span':[source_start, source_end],
                                          'text_sha256':hashlib.sha256(source['text'].encode()).hexdigest()})
                        break
                # A food portion and the carbohydrate target may be in two
                # cited, condition-qualified passages. Every quantity must be
                # covered; unrelated food/actions never enter oral_parts.
                if not supported and oral_parts and _quantities(raw).issubset(
                        set().union(*(quantities for quantities, _ in oral_parts))):
                    supported = [evidence for _, evidence in oral_parts]
                if supported and rule.name == 'injector' and quantity_failure:
                    # Conflicting cited repeat intervals cannot be excused by a
                    # different citation that happens to match the claim.
                    condition = 'claim_quantity_not_supported'
                    issues.append(condition)
                if not supported:
                    issues.append('snake_compression_source_conditions_missing' if restriction_failure else
                                  'transport_method_not_supported' if method_failure else
                                  'claim_quantity_not_supported' if quantity_failure else 'claim_not_supported_by_cited_passage')
                claim = {'rule':rule.name, 'answer_span':[start, end], 'positive':positive,
                               'cited_ids':cited, 'evidence':supported,
                               'status':'blocked' if condition or not supported else 'pattern_supported'}
                if citation_span is not None:
                    claim.update(citation_binding=('repeated_prohibition' if rule.name in ('snake_tourniquet', 'cpr') else 'repeated_instruction'), citation_answer_span=citation_span)
                claims.append(claim)
    detail_issues, detail_claims = check_details(sources, plan, units)
    issues.extend(detail_issues)
    claims.extend(detail_claims)
    explanation_issues, explanation_claims = check_explanations(answer, sources, plan, units)
    issues.extend(explanation_issues)
    claims.extend(explanation_claims)
    return list(dict.fromkeys(issues)), {'coverage':'known_patterns_only', 'claims':claims,
                                       'other_claims':'unverified'}
