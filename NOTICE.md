# Licensing and attribution

Shaked Rashkovits offers the original contributions in this repository under the [MIT license](LICENSE). These include the new method, its [standalone implementation](selection.py), original parts of the optimization, example loader and evaluation tools. OpenAI Codex was used extensively for method design, implementation, testing, analysis and writing.

## Volume Cartographer

The patches modify the dense sampler, lookahead scoring and regression tests in [ScrollPrize/villa at 521da2e0](https://github.com/ScrollPrize/villa/tree/521da2e0150349d3cbff46c549b5cec9ed479a37). The initial changes were prepared in December 2026. The [supplement](next/README.md) includes a cumulative search patch, an [optional change to worker scheduling](next/order/ordered.patch) and two separate experiments for validation and window sizing. Patches and some test records include existing code. The original files and the modified Volume Cartographer as a whole remain under GNU GPL version 3 or later. Keep the upstream notices and licenses with that code. The separate MIT grant covers only the original contributions to the extent that the contributor can license them.

[Volume Cartographer notice and third-party credits](reproduction/NOTICE.txt) | [GNU GPL version 3](reproduction/sheetnormal/notices/GPL-3.0.txt) | [Upstream villa MIT license](reproduction/sheetnormal/notices/MIT.txt) | [Source locations](reproduction/sheetnormal/notices/manifest.json)

## Data and illustrations

The tests use Vesuvius Challenge scans and published fiber predictions for PHercParis4, PHerc0139, PHerc0332, PHerc0814, PHerc1451, PHerc1667 and PHercMANB. The illustrations show paths computed from those inputs, cropped and projected for comparison. The [CT sections](next/order/README.md#inspect-the-paths-on-ct) include resampled oblique views and path overlays from the six sites outside Paris 4. The idea of making individual examples accessible on CT was prompted by [Spareleaf](https://github.com/HyunsikParker/spareleaf). The section renderer and data here are independent of that project. The [directed controls](next/controls/README.md) also use public PHerc1451 and PHercParis4 fiber annotations and include derived coordinates and trace points. Data and derived images are subject to the provider's [data terms](https://scrollprize.org/data#licenses), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) unless otherwise specified. The code license does not relicense those materials. The input manifests give public locations and digests. The source volumes, prediction arrays and native page files stay outside this repository.

Giorgio Angelotti et al., [Vesuvius Challenge - CT Scans of Herculaneum Papyri](https://scrollprize.org/data#how-to-cite), Vesuvius Challenge. See the [public data browser](https://scrollprize.org/data) for access and the full dataset credit.
