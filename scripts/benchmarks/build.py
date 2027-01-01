"""Render ailia NPU Benchmarks and the product summaries from JSON."""
import argparse
import json
import math
from pathlib import Path
import re

from jinja2 import Environment, FileSystemLoader, StrictUndefined

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ENV = Environment(loader=FileSystemLoader(HERE), autoescape=True, undefined=StrictUndefined,
                  trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True)
PRODUCTS = {
    'llm': ('LLM', 'テキスト生成', 'Text generation', 'Gemma 4 E2B'),
    'speech': ('Speech', '音声認識', 'Speech recognition', 'Whisper Large V3 Turbo'),
    'voice': ('Voice', '音声合成', 'Speech synthesis', 'Qwen3-TTS Base 0.6B'),
    'sdk': ('SDK', '画像認識', 'Computer vision', 'YOLOX-S'),
}
PROCESSORS = ('NPU', 'CPU', 'GPU')
FIELDS = {
    'llm': ('decode_tps', 'prefill_tps'),
    'speech': ('seconds', 'realtime', 'cpu_percent'),
    'voice': ('gpt_sovits_rtf', 'qwen3_tts_rtf'),
    'sdk': ('yolox_ms', 'detic_ms'),
}
PRECISION = {'seconds': 3, 'gpt_sovits_rtf': 3, 'qwen3_tts_rtf': 3}
HOME = ['genio520', 'qcs9100', 'mt6991', 'sm8475', 'imx95']


def read_data(name):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'Duplicate key {key} in {name}.json')
            result[key] = value
        return result
    return json.loads((HERE / 'data' / f'{name}.json').read_text(encoding='utf-8'),
                      object_pairs_hook=unique)


def display(value, field):
    if value is None:
        return '—'
    if field.endswith('_ms'):
        return f'{value:,.1f}'
    return f'{value:.{PRECISION.get(field, 2)}f}'


def runtime(label, en):
    if en:
        return label
    return label.replace(' (', '（').replace(')', '）').replace(', ', '、')


def short_label(label):
    if 'Accelerate' in label:
        return 'Apple Accelerate'
    if 'Vulkan' in label:
        return 'GPU ' + label.split(', ')[-1].rstrip(')')
    if label in ('CPU (INT8)', 'Core ML', 'CPU (NEON)'):
        return label
    return label.split(' ')[0]


def validate(key, slug, record):
    if record['source']:
        validate_source(key, slug, record['source'])
    validate_runs(key, slug, record['runs'])
    if 'e4b_runs' in record:
        validate_runs(key, slug, record['e4b_runs'])


def validate_runs(key, slug, runs):
    if not runs:
        raise ValueError(f'Empty result for {slug} in {key}')
    seen = set()
    for run in runs:
        if key == 'llm' and not isinstance(run.get('mtp'), bool):
            raise ValueError(f'Missing MTP setting for {slug}')
        identity = (run['runtime'], run.get('mtp'))
        if identity in seen:
            raise ValueError(f'Duplicate configuration for {slug} in {key}: {identity}')
        seen.add(identity)
        for field in FIELDS[key]:
            value = run[field]
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f'Invalid {field} for {slug}')


def llm_record(versions, version, device):
    # Some CPU/GPU measurements in a later report refer back to a prior release.
    record = versions[version][device]
    runs = list(record['runs'])
    reuse = record.get('reuse_e2b')
    if reuse:
        previous = versions[reuse['version']][device]
        for kind in reuse['processors']:
            other = [r for r in previous['runs'] if processor(r['runtime'], device, 'llm') == kind]
            if not other or any(processor(r['runtime'], device, 'llm') == kind for r in runs):
                raise ValueError(f'Invalid {kind} reference for {device} in {version}')
            runs.extend(dict(r, measured_version=reuse['version']) for r in other)
    return dict(record, runs=runs, version=version)


def validate_source(key, slug, source):
    path, fragment = source.split('#')
    for folder in (ROOT, ROOT / 'en'):
        source = folder / key / path
        if f'id="{fragment}"' not in source.read_text(encoding='utf-8'):
            raise ValueError(f'Missing source for {slug}: {source}#{fragment}')


def home_rows(devices, sdk):
    results = []
    for slug in HOME:
        runs = sdk[slug]['runs']
        cpu = next(r['yolox_ms'] for r in runs if r['runtime'] == 'CPU')
        npu = next(r['yolox_ms'] for r in runs if r['runtime'].startswith('NPU'))
        results.append(dict(slug=slug, name=devices[slug]['label'], backend=devices[slug]['backend'],
                            cpu=cpu, npu=npu))
    return results


def processor(label, device, key):
    if label == 'Apple Accelerate':
        return 'CPU'
    if label == 'Core ML' and device == 'm2' and key == 'voice':
        # The voice/macOS report documents CPU + Neural Engine execution.
        return 'NPU'
    kind = label.split()[0]
    if kind not in PROCESSORS:
        raise ValueError(f'Unknown runtime for {device} in {key}: {label}')
    return kind


def extra_label(slug, name):
    if slug == 'sam-2-1-tiny':
        return name + ' · 1 image'
    if slug == 'gpt-sovits-v2-pro':
        return name + ' (standard)'
    return name.removeprefix('Whisper ')


def soc_comparisons(models_by_product, chips):
    # Reuse the category cells, including the selected runtime and its paired PPS.
    tables = {}
    for key, models in models_by_product.items():
        rows = list(models)
        covered = {extra_label(m['slug'], m['name']) for m in models}
        variants = {name for chip in chips if key in chip['data']
                    for name in chip['data'][key]['extra']} - covered
        # Some sizes and distilled models only occur in the detailed reports.
        rows.extend(model_results(key, None, name, chips) for name in sorted(variants))
        if key == 'speech':
            rows.sort(key=lambda m: m['name'].startswith('Whisper Large'))
        elif key == 'sdk':
            rows.sort(key=lambda m: not m['name'].startswith('YOLOX-S'))
        tables[key] = rows
    return tables


def model_runs(key, slug, name, field, record):
    if key == 'llm':
        if slug == 'gemma-4-e2b':
            return record['runs']
        if slug == 'gemma-4-e4b':
            return record.get('e4b_runs', [])
        raise ValueError(f'Unknown LLM model: {slug}')
    primary = name == PRODUCTS[key][3] or slug in ('detic', 'gpt-sovits-v2-pro')
    runs = list(record['runs']) if primary else []
    for label, value in record['extra'].get(extra_label(slug, name), {}).items():
        runs.append({'runtime': label, field: value})
    return runs


def run_label(run, key, device, slug):
    label = run['runtime']
    if key == 'llm':
        return label.split(' (')[0] + (' ' + label.split(', ')[-1].rstrip(')') if ', ' in label else '')
    if device == 'imx95' and slug in ('yolox-s', 'detic') and label == 'CPU':
        return 'CPU (FP32)'
    return short_label(label)


def cell_label(run, kind, device):
    label = run['runtime']
    if device == 'imx95' and label == 'CPU (NEON)':
        return 'INT8'
    if label == 'Core ML':
        return 'Core ML · CPU + ANE'
    if ', ' in label:
        return label.split(', ')[-1].rstrip(')')
    if 'Accelerate' in label:
        return 'Apple Accelerate'
    if label in ('CPU (ONNX)', 'CPU (llama.cpp)', 'NPU (QNN)', 'NPU (Neuron Adapter)'):
        return ''
    return label.removeprefix(kind).strip(' ()')


def model_results(key, slug, name, chips):
    field = {'qwen3-tts': 'qwen3_tts_rtf', 'detic': 'detic_ms'}.get(slug, FIELDS[key][0])
    unit = {'llm': 'tokens/s', 'speech': 'sec', 'voice': 'RTF', 'sdk': 'ms'}[key]
    selected = {}
    compared_devices = set()
    metrics = [('TPS', field), ('PPS', 'prefill_tps')] if key == 'llm' else [('', field)]

    def make_columns(title):
        return [dict(key=key, name=title, slug=slug, suffix=suffix, unit=unit, cells={})
                for suffix, _ in metrics]

    def fill_columns(columns, device, run, label):
        for column, (_, metric) in zip(columns, metrics):
            value = run[metric]
            if value is not None:
                column['cells'][device] = dict(value=value, text=display(value, metric),
                                               label=label, mtp=run.get('mtp'))

    overview = make_columns(name)
    groups = {kind: make_columns(kind) for kind in PROCESSORS}
    choose = max if key == 'llm' else min
    for chip in chips:
        device = chip['slug']
        record = chip['data'].get(key)
        if not record:
            continue
        runs = model_runs(key, slug, name, field, record)
        # Keep each measurement intact. Display labels need not be unique.
        runs = [dict(r, kind=processor(r['runtime'], device, key),
                     label=run_label(r, key, device, slug)) for r in runs]
        valid = [r for r in runs if r[field] is not None]
        if not valid:
            continue
        selected[device] = sorted(runs, key=lambda r: PROCESSORS.index(r['kind']))
        for kind, columns in groups.items():
            candidates = [r for r in valid if r['kind'] == kind]
            if not candidates:
                continue
            if len(candidates) > 1:
                compared_devices.add(device)
            best = choose(candidates, key=lambda r: r[field])
            detail = cell_label(best, kind, device)
            if best['label'] == 'CPU (FP32)':
                detail = 'FP32'
            if 'measured_version' in best:
                detail = ' · '.join(filter(None, [detail, 'v' + best['measured_version']]))
            fill_columns(columns, device, best, detail)
            if kind == 'NPU' and not chip['reference']:
                fill_columns(overview, device, best, detail)

        if chip['reference']:
            # Keep both M2 LLM metrics on the same Metal run, independent of CPU speed.
            use_metal = device == 'm2' and key == 'llm'
            if use_metal:
                valid = [r for r in valid if r['kind'] == 'GPU' and 'Metal' in r['runtime']]
            if valid:
                ref = choose(valid, key=lambda r: r[field])
                fill_columns(overview, device, ref, 'Metal' if use_metal else short_label(ref['runtime']))
    if not selected:
        raise ValueError(f'No results for {slug}')
    charts = []
    for suffix, metric in metrics:
        values = [r[metric] for runs in selected.values() for r in runs if r[metric] is not None]
        charts.append(dict(metric=metric, title=suffix or unit, maximum=max(values, default=0) or 1,
                           anchor=f"{slug}-runtimes" + ('-pps' if suffix == 'PPS' else '')))
    rows = [chip for chip in chips if chip['slug'] in selected]
    # Category tables compare processors within each metric. SoC pages keep metrics paired.
    columns = [col for metric in zip(*groups.values()) for col in metric]
    return dict(slug=slug, name=name, selected=selected, charts=charts, rows=rows, field=field,
                compared_devices=compared_devices, columns=columns, by_processor=groups, overview=overview,
                has_npu=bool(groups['NPU'][0]['cells']))


def spec_columns(chips, lang):
    columns = []
    for key, unit in [('cpu', 'TFLOPS'), ('gpu', 'TFLOPS'), ('npu', 'TOPS'), ('memory', 'GB/s')]:
        name = ('メモリ帯域' if lang == 'ja' else 'Memory bandwidth') if key == 'memory' else key.upper()
        cells = {}
        for chip in chips:
            parts = chip['specs'][lang][key]
            estimated = parts[-1] in ('（推定）', '(est.)')
            metric = len(parts) - 2 if estimated else len(parts) - 1
            number, _, actual_unit = parts[metric].partition(' ')
            if actual_unit != unit or not re.fullmatch(r'[0-9]+(?:[.][0-9]+)?', number):
                raise ValueError(f"Invalid {key} specification for {chip['slug']} ({lang})")
            cells[chip['slug']] = dict(value=number, details=parts[:metric],
                                       estimate=parts[-1] if estimated else '')
        columns.append(dict(key=key, name=name, unit=unit, cells=cells))
    return columns


def report_titles(root, key, paths):
    # Use the independent report titles, never parse measurements out of HTML.
    titles = {}
    for path in paths:
        text = (root / key / path).read_text(encoding='utf-8')
        titles[path] = re.search(r'<h1>([^<]+)</h1>', text)[1]
    return titles


def render_all():
    devices = read_data('devices')
    reports = read_data('reports')
    versions = read_data('llm')
    # The first (newest) available version for each device supplies the hub and SoC pages.
    datasets = {key: read_data(key) for key in PRODUCTS if key != 'llm'}
    datasets['llm'] = {}
    for version, records in versions.items():
        for slug, record in records.items():
            validate('llm', slug, record)
            if slug not in devices:
                raise ValueError(f'Unknown device {slug} in LLM {version}')
            if slug not in datasets['llm']:
                datasets['llm'][slug] = llm_record(versions, version, slug)
    extra_fields = {'sdk': 'other_ms', 'speech': 'other_seconds', 'voice': 'other_rtf'}
    for key, records in datasets.items():
        for slug, record in records.items():
            if slug not in devices:
                raise ValueError(f'Unknown device {slug}')
            if key != 'llm':
                validate(key, slug, record)
            record['extra'] = record.get(extra_fields.get(key), {})
    for slug, device in devices.items():
        if not re.fullmatch('[a-z0-9-]+', slug):
            raise ValueError(f'Invalid device slug {slug}')
        device['slug'] = slug
        device.setdefault('reference', False)
        name = device['name']
        device['label'] = name if name.startswith('Snapdragon') else device['vendor'] + ' ' + name
        device['data'] = {key: datasets[key][slug] for key in PRODUCTS if slug in datasets[key]}
        device['models'] = ', '.join(PRODUCTS[key][3] for key in device['data'])
        device['guide'] = device['backend'].lower().replace(' ', '_')
        if not device['data']:
            raise ValueError(f'No measurements for {slug}')
    priority = ['qcs6490', 'genio520', 'imx95', 'qcs9100']
    chips = [devices[s] for s in dict.fromkeys(priority + list(devices))]
    vendors = {'Qualcomm': 0, 'MediaTek': 1, 'NXP': 2}
    chips.sort(key=lambda chip: (chip['reference'], vendors.get(chip['vendor'], len(vendors))))
    outputs = {}

    def block(path, marker, template, **context):
        text = outputs.get(path) or path.read_text(encoding='utf-8')
        start, end = f'<!-- benchmark:{marker} -->', f'<!-- /benchmark:{marker} -->'
        if text.count(start) != 1 or text.count(end) != 1:
            raise ValueError(f'Expected one {marker} block in {path}')
        before, rest = text.split(start)
        _, after = rest.split(end)
        content = ENV.get_template(template).render(devices=devices, **context)
        outputs[path] = before + start + '\n' + content.rstrip() + '\n' + end + after

    routes = ['benchmark/'] + [f'soc/{slug}/' for slug in devices]
    for key in PRODUCTS:
        for model in reports[key]['models']:
            if not re.fullmatch('[a-z0-9-]+', model) or model in ('summary', 'details'):
                raise ValueError(f'Invalid model slug {model}')
        routes.append(f'{key}/benchmark.html')
    if len(set(routes)) != len(routes):
        raise ValueError('Duplicate benchmark URL')
    block(ROOT / 'sitemap.xml', 'routes', 'routes.jinja', routes=routes)
    models_by_product = {
        key: [model_results(key, slug, name, chips) for slug, name in reports[key]['models'].items()]
        for key in PRODUCTS
    }
    # Keep the existing E2B release anchors and list reused measurements only
    # under the release that actually measured them.
    for key, models in models_by_product.items():
        for model in models:
            if model['slug'] == 'gemma-4-e2b':
                model['summaries'] = {
                    version: {device: sorted(record['runs'],
                                             key=lambda r: PROCESSORS.index(processor(r['runtime'], device, key)))
                              for device, record in records.items()}
                    for version, records in versions.items()
                }
            else:
                model['summaries'] = {'': model['selected']}
    soc_models = soc_comparisons(models_by_product, chips)
    for lang in ('ja', 'en'):
        en = lang == 'en'
        root = ROOT / ('en' if en else '')
        context = dict(en=en, lang=lang, t=lambda ja, english: english if en else ja,
                       products=PRODUCTS, fields=FIELDS, runtime=runtime, display=display)
        block(root / 'index.html', 'home', 'home.jinja',
              results=home_rows(devices, datasets['sdk']), **context)

        def write_page(route, **params):
            up = '../' * route.count('/')
            path = root / route
            if route.endswith('/'):
                path /= 'index.html'
            outputs[path] = ENV.get_template('page.jinja').render(
                route=route, up=up, assets=up + ('../' if en else ''),
                devices=devices, chips=chips, reports=reports, **params, **context)

        write_page('soc/', chip=None, category=None, columns=spec_columns(chips, lang))
        for chip in chips:
            write_page(f"soc/{chip['slug']}/", chip=chip, category=None,
                       soc_models=soc_models, processors=PROCESSORS, versions=versions)

        overview = []
        for key in PRODUCTS:
            info = reports[key]
            models = models_by_product[key]
            overview.extend(models[0]['overview'])
            params = dict(chip=None, category=key, models=models,
                          info=info[lang],
                          details=report_titles(root, key, info['reports']))
            write_page(f'{key}/benchmark.html', **params)
        write_page('benchmark/', chip=None, category=None, columns=overview, rows=chips)
    return outputs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Report stale HTML without writing files')
    args = parser.parse_args()
    stale = []
    for path, html in render_all().items():
        if path.exists() and path.read_text(encoding='utf-8') == html:
            continue
        if args.check:
            stale.append(str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(html, encoding='utf-8')
    if stale:
        raise SystemExit('Regenerate: ' + ', '.join(stale))
