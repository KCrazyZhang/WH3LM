"""Predictable, Windows-safe names; never allow an arbitrary output path."""
import hashlib
import re

PACK_NAME = '!!!!!WH3CN_Custom_Mod_Compilation.pack'
PREFIX = '!!!!!WH3CN_Custom_Mod_Compilation__'
_PROFILE = re.compile(r'!+wh3cn_custom_mod_compilation__[a-z0-9_-]{1,48}_[0-9a-f]{16}\.pack', re.I | re.ASCII)
_LEGACY = re.compile(r'!*(?:wh3lm_custom_cn(?:_priority_test)?|wh3cn_custom_mod_compilation)\.pack', re.I | re.ASCII)

def generated_name(name):
    return bool(_PROFILE.fullmatch(name) or _LEGACY.fullmatch(name))

def validate(name):
    if name != PACK_NAME and not _PROFILE.fullmatch(name):
        raise ValueError('Invalid WH3LM output filename')
    return name

def for_report(report, mode='fixed', label=''):
    if mode == 'fixed':
        return PACK_NAME
    if mode != 'playset' or not report.get('playset'):
        raise ValueError('Invalid output mode or missing playset ID')
    # ASCII slug keeps compatibility with loaders that reject Unicode PACK names.
    raw = label or report.get('playset_name') or ''
    slug = re.sub(r'[^a-z0-9_-]+', '_', str(raw).lower()).strip('_-')[:48] or 'playset'
    identity = str(report.get('playset_source', 'wyccc')) + '\0' + str(report['playset'])
    tag = hashlib.sha256(identity.encode('utf-8')).hexdigest()[:16]
    return validate(f'{PREFIX}{slug}_{tag}.pack')
