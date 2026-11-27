from __future__ import annotations
import copy
import re
from ..errors import ProjectValidationError

VERSION = 2
CORNERS = ('MAX', 'TYP', 'MIN')
STATES = ('AUTO_MATCH', 'MANUAL', 'UNRESOLVED', 'STALE')
SOURCES = {'Model Source': 'model', 'MSI Source': 'msi', 'SPF Source': 'spf', 'TB Template Source': 'template'}
SOURCE_ALIASES = {'T2B Source': 'template', 'TB Template Source': 'template'}
TOPOLOGY_LABELS = {'SE': '单端', 'DIFF': '真差分', 'PSEUDO_DIFF': '假差分'}
RX_TOPOLOGY_LABELS = {'SE': '单端', 'DIFF': '差分'}


def normalize_topology(value):
    raw = str(value or '').strip()
    aliases = {'单端': 'SE', '真差分': 'DIFF', '差分': 'DIFF', '假差分': 'PSEUDO_DIFF', 'PSEUDO': 'PSEUDO_DIFF'}
    return aliases.get(raw, raw.upper())


def topology_label(value, direction='DRV'):
    code = normalize_topology(value)
    labels = RX_TOPOLOGY_LABELS if str(direction).upper() == 'RCV' else TOPOLOGY_LABELS
    return labels.get(code, str(value or ''))


def topology_for(module, direction):
    key = str(direction).lower() + '_topology'
    return normalize_topology(module.get(key) or module.get('topology', ''))


def role_pins(direction, topology):
    direction, topology = str(direction).upper(), normalize_topology(topology)
    if direction == 'RCV':
        if topology == 'SE':
            return [('input', '输入'), ('power', '电源'), ('ground', '地')]
        return [('input_p', '差分输入P'), ('input_n', '差分输入N'), ('power', '电源'), ('ground', '地')]
    if topology == 'SE':
        return [('enable', '使能'), ('input', '输入'), ('power', '电源'), ('ground', '地'), ('output', '输出')]
    if topology == 'DIFF':
        return [('enable', '使能'), ('input', '输入'), ('power', '电源'), ('ground', '地'), ('output_p', '差分输出P'), ('output_n', '差分输出N')]
    if topology == 'PSEUDO_DIFF':
        return [('enable', '使能'), ('input', '输入'), ('power', '电源'), ('ground', '地'), ('output_p', '输出P'), ('output_n', '输出N')]
    return []


def empty():
    return dict(schema_version=VERSION, sources={key: '' for key in SOURCES.values()}, modules=[],
                corners={c: {f: '' for f in ('process', 'temperature', 'tr', 'tf', 'spf_key')} for c in CORNERS},
                voltages=[], signals=[], pins=[], appends=[], overrides=[], msi_mappings=[],
                provenance={}, resolved={}, issues=[], tb_designs={}, tb_generation_mode='compatibility')


def validate_shape(data):
    if not isinstance(data, dict) or data.get('schema_version') not in (1, VERSION):
        raise ProjectValidationError('VNEXT_SCHEMA', '不支持的 VNext 配置版本')
    for key in ('sources', 'corners', 'provenance'):
        if not isinstance(data.get(key), dict):
            raise ProjectValidationError('VNEXT_SCHEMA', '配置字段格式错误：' + key)
    for key in ('modules', 'voltages', 'signals', 'pins', 'appends', 'overrides', 'msi_mappings'):
        if not isinstance(data.get(key), list) or any(not isinstance(r, dict) for r in data[key]):
            raise ProjectValidationError('VNEXT_SCHEMA', '配置表格式错误：' + key)
    if 'tb_designs' not in data:
        data['tb_designs'] = {}
    if not isinstance(data['tb_designs'], dict):
        raise ProjectValidationError('VNEXT_SCHEMA', '配置字段格式错误：tb_designs')
    data.setdefault('tb_generation_mode', 'compatibility')
    if data['tb_generation_mode'] not in ('compatibility', 'native'):
        raise ProjectValidationError('VNEXT_SCHEMA', 'TB 生成模式不受支持')
    # Incomplete values are intentionally valid storage/export data.


def parse_rons(raw):
    pieces = re.split(r'[,，;；、\s]+', str(raw).strip())
    if not pieces or pieces == ['']:
        raise ValueError('Ron 必须填写正整数列表，例如 30,34,40')
    if any(not p.isdigit() or int(p) <= 0 for p in pieces):
        raise ValueError('Ron 只允许正整数，以逗号、分号或空格分隔')
    return list(dict.fromkeys(int(p) for p in pieces))


def directions(module):
    value = module.get('generate_type', '').upper()
    return ('DRV', 'RCV') if value == 'BOTH' else ((value,) if value in ('DRV', 'RCV') else ())


def payload(data):
    """Storage facade for the existing project/tree; generator uses adapter only."""
    from ..models import empty_config_payload
    result = empty_config_payload()
    result['vnext'] = copy.deepcopy(data)
    result['roots'].update(data['sources'])
    for row in data['modules']:
        try:
            rons = parse_rons(row.get('ron', ''))
        except ValueError:
            rons = []
        result['modules'].append(dict(name=row.get('name', ''), generate_type=row.get('generate_type', ''),
            impedances=rons, ibis_io_voltage_domain=row.get('io_domain', ''), ibis_vih_voltage_domain=row.get('vih_domain', ''),
            tr={c: data['corners'][c].get('tr', '') for c in CORNERS}, tf={c: data['corners'][c].get('tf', '') for c in CORNERS}))
    for c in CORNERS:
        result['corners'][c].update({f: data['corners'][c].get(f, '') for f in ('process', 'temperature', 'spf_key')})
        result['corners'][c]['voltages'] = {r.get('domain', ''): r.get(c, '') for r in data['voltages'] if r.get('domain')}
    result['voltage_order'] = [r['domain'] for r in data['voltages'] if r.get('domain')]
    return result
