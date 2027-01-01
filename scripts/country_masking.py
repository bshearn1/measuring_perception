"""Mask country mentions using the detection patterns in process_sentences.py."""

import re
from pathlib import Path
from runpy import run_path

MASK = 'countryentity'  # one token for TF-IDF and simple_preprocess; not an English word

_patterns = run_path(str(Path(__file__).with_name('process_sentences.py')))
_multi_word = _patterns['MW_PATTERN']
_word = _patterns['WORD_RE']
_single_words = _patterns['single_word_lookup']
detect_countries = _patterns['detect_countries']

# The India names inside INDIA_SELF_REF; its pronouns and "the nation" phrases are not country names.
_india_names = re.compile(
    r'\b(?:Bharat|Bharati|Bharatiya|Bharatiyata|Hindustan|Hindustani|Hindusthan)\b',
    re.IGNORECASE,
)

# Everything below extends the baseline with variants found in the training sentences.
# Regions (Latin America, Indo-Pacific, Africa, Asia) are deliberately left alone.
_EXTRA_WORDS = set('''
    korea korean koreans lanka lankan lankans emirates hongkong anguilla montserrat caicos
    grenadines nevis jamahiriya thimpu salvador kampuchean britisher britishers englishman
    frenchmen somalian brazilia netherland surinam luxemburg luxemberg comores saharawi
    kyrghyz kyrghyzstan kyrghystan kyrgystan kryghyzstan kyrghzystan krygyzhistan kyzgystan
    kirghizstan kirghizia tajikstan tadjikistan kazakhistan kazakhastan kazakhsthan kazakistan
    kazhakhstan kazhakistan turkemenistan ukranian ethopia tavalu herzogovina portugese
    philppines phillipines phillippines jordon equador solvak yogoslavia mautitius mongoloia
    myamar myanmarese vietnames japanase nepalise slovania moracco paklstan crotian beramuda
    afahanistan afghanisthan belurussia belorussia indien
'''.split())
_TERMS = set(_single_words) | _EXTRA_WORDS

_phrases = re.compile(
    r"\bUnited[\s-]+States[\s-]+of[\s-]+America\b"
    r"|\bWashington(?:,?\s+D\.?\s?C(?:\.|\b))?(?!\w)"
    r"|\b(?:Bangla[\s-]+Desh|Nay[\s-]*Pyi[\s-]*Taw|C[oô]te\s+d\s?['’]\s?Ivoire|Cook\s+Islands"
    r"|Turks\s+and\s+Caicos|El-Salvador|Sri-Lankan?s?"
    r"|St\.?\s+(?:Petersburg|Lucia|Vincent|Kitts))\b",
    re.IGNORECASE,
)

# Case-sensitive: lower-case "us", "male" or "rok" are ordinary words. The all-caps
# fragments are names broken apart in the source text, e.g. "BA NGLADESH".
_abbreviations = re.compile(
    r'(?<![A-Za-z.])(?:U\.\s?S\.(?:\s?A\b\.?)?|U\.\s?K\.)'
    r'|(?<!LET )\b(?:US|USA|UK|ROK|SADR|Pak|PAK)\b'
    r'|\bMale\b(?!\s*(?:/|and [Ff]emale|[Ff]emale))'
    r'|\b(?:DIA|KISTAN|NGLADESH|MIBIA|RMANY|URITIUS|MBABWE|GHANISTAN|GOSLAVIA|NZANIA|STRIA'
    r'|AILAND|STRALIA|ETNAM|ITZERLAND|NGOLIA|HRAIN|ROCCO|LDIVES|LAYSIA|GERIA|RAINE|GENTINA'
    r'|UGUAY|NMARK|DONESIA|MBODIA|BEKISTAN|LGIUM|YCHELLES|ZAKHSTAN)\b'
)

_america = re.compile(r'\b(?P<region>(?:Latin|South|North|Central)[\s-]+)?America\b', re.IGNORECASE)

# "Indo-US", "Sino-Soviet", "Anglo-French"
_prefixes = re.compile(
    r'\b(?:Indo|Sino|Anglo|Franco|Russo)\b'
    r'(?![\s-]+(?:Pacific|Aryan|Gangetic|European|Islamic|Saracenic|Saxon)\b)',
    re.IGNORECASE,
)

# Splits run-together tokens such as "IndiaChina", "IndiaUS" or "PMOIndia".
_camel_parts = re.compile(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+')
_FUSED_ONLY = {'Indo', 'Sino', 'Anglo', 'US', 'USA', 'UK', 'ROK'}


def _is_term(word):
    lower = word.lower()
    if lower in _TERMS:
        return True
    # Possessives that lost their apostrophe: "INDIAS", "Pakistans".
    return word[0].isupper() and lower.endswith('s') and len(lower) > 4 and lower[:-1] in _TERMS


def _mask_word(match):
    word = match.group(0)
    if _is_term(word):
        return MASK
    # WORD_RE keeps "India's" as one token, which the dictionary alone would miss.
    stem, apostrophe, suffix = word.partition("'")
    if suffix.lower() == 's' and stem.lower() in _TERMS:
        return MASK + apostrophe + suffix
    parts = _camel_parts.findall(stem)
    if len(parts) > 1:
        masked = [MASK if part in _FUSED_ONLY or _is_term(part) else part for part in parts]
        if MASK in masked:
            # Hyphenate so that adjacent masks remain separate tokens.
            return '-'.join(masked) + apostrophe + suffix
    return word


def _mask_once(sentence):
    masked = _phrases.sub(MASK, sentence)
    masked = _multi_word.sub(MASK, masked)
    masked = _india_names.sub(MASK, masked)
    masked = _abbreviations.sub(MASK, masked)
    masked = _america.sub(lambda m: m.group(0) if m.group('region') else MASK, masked)
    masked = _prefixes.sub(MASK, masked)
    return _word.sub(_mask_word, masked)


def mask_countries(sentence):
    # Splitting a fused token ("BrazilSouth Africa") can expose another name, so repeat until stable.
    while (masked := _mask_once(sentence)) != sentence:
        sentence = masked
    return sentence
