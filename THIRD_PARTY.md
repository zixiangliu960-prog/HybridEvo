# Third-party dependencies and attribution

HybridEvo's own source is released under MIT. Upstream environments are installed as dependencies; their simulator implementations, games, annotations, model weights and complete experiment logs are not bundled here.

| Dependency | Upstream license | Citation |
|---|---|---|
| ALFWorld | [MIT](https://github.com/alfworld/alfworld/blob/master/LICENSE) | Shridhar et al., [ALFWorld: Aligning Text and Embodied Environments for Interactive Learning](https://arxiv.org/abs/2010.03768), ICLR 2021. Use the citation supplied by the [upstream project](https://github.com/alfworld/alfworld). |
| ScienceWorld | [Apache-2.0](https://github.com/allenai/ScienceWorld/blob/main/LICENSE) | Wang et al., [ScienceWorld: Is your Agent Smarter than a 5th Grader?](https://aclanthology.org/2022.emnlp-main.775/), EMNLP 2022. The [upstream README](https://github.com/allenai/ScienceWorld#citation) supplies BibTeX. |
| TextWorld | [MIT](https://github.com/microsoft/TextWorld/blob/main/LICENSE) | Côté et al., [TextWorld: A Learning Environment for Text-based Games](https://arxiv.org/abs/1806.11532). |

The search/validation split follows [Harness-Delta Attribution](https://arxiv.org/abs/2610.22466). Only identifier manifests generated for this project are included. No HDA implementation is copied or imported: its reference checkout supplied no license grant for redistribution. Benchmark resources remain subject to their own upstream terms; the download/rebuild script retrieves them from official releases into an ignored local directory.

The operating-system sandbox copies the local Python standard library, interpreter and libseccomp into an ignored, machine-local runtime tree. Those files are not part of the repository or MIT grant. Their installed system licenses continue to apply.
