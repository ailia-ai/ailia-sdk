# ailia Documentation

The ailia SDK is an inference engine that supports cross-platform operation. ONNX can perform GPU inference using Metal and Vulkan. It offers a model library with over 400 types and supports advanced pre-processing and post-processing. Bindings are provided for Python, C++, C#, and Flutter.

**[Full Documentation Site (docs.ailia.ai)](https://docs.ailia.ai/en/)**

## ailia NPU Benchmarks

[Compare devices and models](benchmark/) or browse [SoC specifications](soc/).
Edit the [JSON data](scripts/benchmarks/data/) and [Jinja templates](scripts/benchmarks/).
Commit the regenerated HTML and sitemap alongside those sources. Hosting requires no build step.

```sh
python3 -m pip install 'Jinja2>=3.1,<4'
python3 scripts/benchmarks/build.py
python3 scripts/benchmarks/build.py --check
python3 -B scripts/benchmarks/test_build.py
```

To check the model tabs, tables, chart links and mobile layouts, run
`node scripts/benchmarks/test_pages.cjs` with the Node.js `playwright` package
and its Chromium browser installed. The tests load the local HTML and block external requests.

The data represents published measurements, including averages and other aggregates.
Each device key is its URL slug. Add hardware and localized specifications to
`devices.json` and measurements to the applicable product files. Each record links
to its source via `source` and lists execution environments under `runs`. Use
`null` for a missing metric and omit a product record when no result is available.
LLM releases are stored newest first. Each device uses its first available release.
Store E2B measurements in `runs` and E4B measurements in `e4b_runs`.
Keep each precision and MTP setting in a separate entry with both decode TPS
and prefill PPS. Use `reuse_e2b` to reference processors measured in an older
release instead of copying their values into a newer release.

For Whisper, `qnn_bytes` maps model slugs to QNN file sizes in bytes.
Use the package manifest for the release. Only populate `other_seconds` from
timed transcriptions with model loading and warmup excluded.

The six QCS9100 results come from the ailia-speech report at
`docs/qnn/benchmarks/qcs9075/int16/comparison.json`. The board identifies
itself as QCS9075 and QNN reports QCS9100. The December 10, 2026 measurements
for Medium and Large V3 Turbo are unchanged. The January 2, 2027 session
added Tiny, Base, Small and Large V3 with the same Speech 1.6.1 runtime.
Each model has a `cpu/` and an `npu/` directory under `int16/<model>/`.
Use the three-run means in the report. The separate startup checks include
model loading.

For per-model memory measurements, `peak_memory_kib` maps each model to its
peak process memory in KiB by runtime. For Voice, take the maximum
`max_rss_kib` across all sentences and trials for each model and runtime.
The Windows metric is the peak working set. Other platforms use peak RSS.
Older Voice summaries with only rounded GiB values use `peak_memory_gib`.

The script builds Japanese and English pages for the hub, categories and SoCs.
Each product's `benchmark.html` opens the first model by default.
Link to a model using its slug, e.g. `speech/benchmark.html#whisper-tiny`.
With JavaScript disabled the tabs link to sections on the same page.
`reports.json` defines the model tabs and detailed report links. The first
model of each category appears on the hub. On the hub only NPU runs are eligible,
except on devices marked `"reference": true`. The default vendor order is Qualcomm,
MediaTek, then NXP. Reference devices use the fastest run per model and stay below the sorted results. TPS and PPS
always come from the same run, selected by decode TPS. Each model tab shows the fastest valid run for each processor in NPU, CPU, GPU order.
Each tab has its own runtime table and graphs. The LLM charts show TPS and PPS
separately. The E2B tables group runs by the release used for measurement.
The SoC specs tab after Computer vision opens the specification index at `soc/`.
It uses `devices.json` and the localized
`spec-notes.*.jinja` files for the estimation methods and sources.
Keep the generation markers in the documentation home pages and sitemap. Detailed reports, figures and their
test conditions are maintained separately. Use a null source when only the
category summary is available.

## Library Documentation

- [ailia SDK](sdk/) - ONNX inference API (Python, C++, Unity, Flutter, JNI)
- [ailia Tokenizer](tokenizer/) - Tokenization for NLP text encoding and decoding
- [ailia Speech](speech/) - Speech recognition (Speech2Text)
- [ailia Voice](voice/) - Text-to-speech synthesis
- [ailia LLM](llm/) - Local LLM inference with GGUF support
- [ailia Tracker](tracker/) - Object movement tracking
- [ailia TFLite](tflite/) - TFLite inference

## Materials

- [Release note](https://github.com/ailia-ai/ailia-sdk/wiki)
- [Download a free evaluation version of ailia SDK](https://axip-console.appspot.com/trial/terms/AILIA?lang=en)
- [YouTube Channel](https://www.youtube.com/channel/UCN-KzWACywDpBNOQ6FkIm0g)

## Contact

- [ailia Inc.](https://ailia.ai/en/)

