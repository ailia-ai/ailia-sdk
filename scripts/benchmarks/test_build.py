"""Regression checks for the benchmark data and generated documents."""
import re
import unittest

import build


def gemma_cells(runs, model='e2b'):
    record = {'runs' if model == 'e2b' else 'e4b_runs': runs}
    chip = dict(slug='test', reference=False, data={'llm': record})
    result = build.model_results('llm', 'gemma-4-' + model, 'Gemma 4 ' + model.upper(), [chip])
    return {(col['name'], col['suffix']): col['cells'].get('test') for col in result['columns']}


class BenchmarkTests(unittest.TestCase):
    def test_different_precisions_and_mtp_are_distinct(self):
        runs = [
            dict(runtime='NPU (QNN, INT16)', mtp=True, decode_tps=24, prefill_tps=800),
            dict(runtime='NPU (QNN, FP16)', mtp=True, decode_tps=10, prefill_tps=1300),
            dict(runtime='NPU (QNN, INT16)', mtp=False, decode_tps=20, prefill_tps=900),
        ]
        for order in [runs, list(reversed(runs))]:
            build.validate_runs('llm', 'test', order)
            cells = gemma_cells(order)
            self.assertEqual(cells['NPU', 'TPS']['value'], 24)
            self.assertEqual(cells['NPU', 'PPS']['value'], 800)
            self.assertEqual(cells['NPU', 'TPS']['label'], 'INT16')
            self.assertTrue(cells['NPU', 'TPS']['mtp'])
        with self.assertRaises(ValueError):
            build.validate_runs('llm', 'test', runs + runs[:1])
        runs[0]['prefill_tps'] = None
        self.assertIsNone(gemma_cells(runs)['NPU', 'PPS'])

    def test_m2_overview_uses_metal(self):
        record = build.read_data('llm')['1.6.0']['m2']
        chip = dict(slug='m2', reference=True, data={'llm': record})
        result = build.model_results('llm', 'gemma-4-e2b', 'Gemma 4 E2B', [chip])
        cells = [col['cells']['m2'] for col in result['overview']]
        self.assertEqual([(cell['label'], cell['value']) for cell in cells],
                         [('Metal', 50.13), ('Metal', 563.53)])
        self.assertEqual(result['by_processor']['CPU'][0]['cells']['m2']['value'], 50.8)

    def test_e4b_pairs(self):
        # 1,000 generated tokens and 2,048 prompt tokens from the linked reports.
        expected = {
            'sm8735': {'NPU': (15.19, 638.97, True), 'CPU': (10.29, 42.25, True)},
            'sm7635': {'NPU': (3.19, 134.68, False), 'CPU': (6.94, 26.87, True)},
            'sc8380xp': {'NPU': (13.48, 581.69, True)},
            'mt6991': {'NPU': (10.92, 224.74, True), 'CPU': (10.57, 15.02, True)},
            'genio520': {'NPU': (6.16, 129.69, True), 'CPU': (5.51, 16.06, True)},
            'm2': {'CPU': (29.43, 95.20, True), 'GPU': (27.49, 293.49, True)},
            'imx95': {'NPU': (2.01, 33.45, False), 'CPU': (1.58, 2.84, False)},
        }
        data = build.read_data('llm')['1.6.0']
        for device, kinds in expected.items():
            cells = gemma_cells(data[device]['e4b_runs'], 'e4b')
            for kind, pair in kinds.items():
                with self.subTest(device=device, kind=kind):
                    self.assertEqual((cells[kind, 'TPS']['value'], cells[kind, 'PPS']['value'],
                                      cells[kind, 'TPS']['mtp']), pair)

    def test_qcs9100_model_sizes_are_not_timings(self):
        data = build.read_data('speech')['qcs9100']
        self.assertEqual(len(data['qnn_bytes']), 6)
        self.assertEqual(data['qnn_bytes']['whisper-tiny'], 83333120)
        for prefix in ('', 'en'):
            page = (build.ROOT / prefix / 'soc/qcs9100/index.html').read_text(encoding='utf-8')
            section = page.split('id="speech">')[1].split('</section>')[0]
            self.assertEqual(section.count(' MiB</small>'), 6)
            tiny = section.split('>Tiny<')[1].split('</tr>')[0]
            self.assertIn('79.5 MiB', tiny)
            self.assertIn('1.048', tiny)
            self.assertIn('5.153', tiny)
            self.assertEqual(section.count('class="npu-run"'), 6)
            self.assertEqual(section.count('<td>—</td>'), 6)
            self.assertIn('5.035', section)
            self.assertIn('2.255', section)

    def test_peak_memory(self):
        for prefix in ('', 'en'):
            root = build.ROOT / prefix / 'soc'
            for device, expected in [('qcs9100', ['1.66', '6.48', '2.10', '5.38']),
                                     ('mt6991', ['0.22', '0.61', '1.40', '5.26']),
                                     ('m2', ['1.75', '5.34'])]:
                page = (root / device / 'index.html').read_text(encoding='utf-8')
                memory = page.split('id="memory">')[1].split('</section>')[0]
                self.assertEqual(memory.count('<table'), 2 if device in ('mt6991', 'qcs9100') else 1)
                self.assertIn('Core ML' if device == 'm2' else 'NPU', memory)
                for value in expected:
                    self.assertIn(f'<td>{value}</td>', memory)

    def test_published_whisper_variants(self):
        models = build.read_data('reports')['speech']['models']
        self.assertEqual(set(models), {'whisper-' + name for name in
                         ('tiny', 'base', 'small', 'medium', 'large-v3-turbo', 'large-v3')})
        for prefix in ('', 'en'):
            root = build.ROOT / prefix
            for name in ('speech/benchmark.html', 'speech/macos-bench.html', 'soc/m2/index.html'):
                html = (root / name).read_text(encoding='utf-8')
                self.assertNotIn('>Large</', html)
                self.assertNotIn('id="whisper-large"', html)
                self.assertIn('Large V3 Turbo', html)
                self.assertIn('Large V3<', html)

    def test_version_references(self):
        versions = build.read_data('llm')
        for device, kinds in [('sc8380xp', ['CPU', 'GPU']), ('qcs9100', ['CPU'])]:
            record = build.llm_record(versions, '1.6.0', device)
            reused = [r for r in record['runs'] if 'measured_version' in r]
            self.assertEqual([r['runtime'].split()[0] for r in reused], kinds)
            for run in reused:
                self.assertEqual(run.pop('measured_version'), '1.5.1')
                self.assertIn(run, versions['1.5.1'][device]['runs'])

    def test_benchmark_metadata_and_getting_started(self):
        devices = build.read_data('devices')
        for lang in ('ja', 'en'):
            root = build.ROOT / ('en' if lang == 'en' else '')
            brand = 'ailia' if lang == 'en' else 'アイリア'
            for key in build.PRODUCTS:
                guide = (root / key / 'index.html').read_text(encoding='utf-8')
                heading = 'Getting Started' if lang == 'en' else 'はじめに'
                self.assertIn(f'<h2 class="section-title">{heading}</h2>', guide)
            notice = ('These benchmarks show inference performance with ailia on each SoC.'
                      if lang == 'en' else '本ベンチマークは、各SoC上でアイリアを使用した際の推論性能を示しています。')
            pages = [root / key / 'benchmark.html' for key in build.PRODUCTS]
            pages.extend([root / 'benchmark/index.html', root / 'soc/index.html'])
            for slug, chip in devices.items():
                path = root / 'soc' / slug / 'index.html'
                pages.append(path)
                with self.subTest(page=path):
                    html = path.read_text(encoding='utf-8')
                    title = html.split('<title>')[1].split('</title>')[0]
                    self.assertTrue(title.startswith(chip['vendor'] + ' ' + chip['name']))
                    self.assertIn('NPU Benchmark', title)
                    self.assertTrue(title.endswith(' | ' + brand))
                    self.assertIn(f'property="og:title" content="{title}"', html)
                    self.assertIn(f'name="twitter:title" content="{title}"', html)
            for path in pages:
                with self.subTest(page=path):
                    html = path.read_text(encoding='utf-8')
                    self.assertIn(brand + ' NPU Benchmarks', html)
                    if lang == 'ja':
                        self.assertNotIn('ailia NPU Benchmarks', html)
                    self.assertEqual(html.count(notice), 1)
                    self.assertNotIn('/trial/terms/', html)
                    links = html.split('<div class="get-started">')[1].split('</div>')[0]
                    targets = [(path.parent / href).resolve() for href in re.findall(r'href="([^"]+)"', links)]
                    keys = [path.parent.name] if path.name == 'benchmark.html' else build.PRODUCTS
                    self.assertEqual(targets, [root / key for key in keys])

    def test_generated_pages(self):
        for path, content in build.render_all().items():
            with self.subTest(page=path.relative_to(build.ROOT)):
                self.assertTrue(path.read_text(encoding='utf-8') == content, 'Regenerate HTML')
        for prefix in ('', 'en'):
            for key in ('sdk', 'speech', 'voice'):
                page = build.ROOT / prefix / key / 'macos-bench.html'
                self.assertIn('class="guide-related" href="../setup/python/mac.html"',
                              page.read_text(encoding='utf-8'))
                self.assertTrue((page.parent / '../setup/python/mac.html').is_file())


if __name__ == '__main__':
    unittest.main()
