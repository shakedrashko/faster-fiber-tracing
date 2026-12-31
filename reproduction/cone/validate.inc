                    CandidateScoringScratch exhaustive;
                    buildCandidateTasks(exhaustive.tasks, exhaustive.candidatePoints,
                        expanded, generationOffsets, generationStep);
                    if (exhaustive.tasks.size() != theoretical)
                        throw std::logic_error("wrong full size");
                    std::vector<size_t> identity(theoretical);
                    std::iota(identity.begin(), identity.end(), size_t(0));
                    exhaustive.frontierCandidates.resize(theoretical);
                    FrontierScoreOutput fullView{&exhaustive.frontierCandidates,
                        &targetPlanes, acceptThresholdVoxels, &identity, 0};
                    exhaustive.samplingWindow = std::move(sc.samplingWindow);
                    FiberTraceProfile witness{};
                    const auto& truth = scoreCandidateTasks(predictions, normalSampler,
                        expanded, exhaustive.tasks, exhaustive.candidatePoints, request.config,
                        advanced + 1, {}, &fullView, exhaustive, &witness);
                    if (!exhaustive.samplingWindow || witness.samplingWindowLoads ||
                        witness.samplingWindowFallbacks || truth.size() != theoretical)
                        throw std::logic_error("unproved dense selection");
                    sc.samplingWindow = std::move(exhaustive.samplingWindow);
                    for (size_t k = 0; k < sc.tasks.size(); ++k) {
                        const auto& t = sc.tasks[k];
                        const size_t j = size_t(t.beamIndex) * siblings + k % siblings;
                        if (j >= theoretical || exhaustive.tasks[j].beamIndex != t.beamIndex ||
                            exhaustive.tasks[j].direction != t.direction ||
                            exhaustive.candidatePoints[j] != sc.candidatePoints[k])
                            throw std::logic_error("deferred task mismatch");
                    }
                    auto winners = [&](const auto& list) {
                        return selectFrontierCandidateIndices(list, request.config.beamWidth,
                            request.config.beamPruneDistanceVoxels);
                    };
                    const auto got = winners(sc.frontierCandidates);
                    const auto all = winners(exhaustive.frontierCandidates);
                    if (got.size() != all.size()) throw std::logic_error("wrong beam size");
                    for (size_t k = 0; k < got.size(); ++k) {
                        const auto& i = sc.frontierCandidates.at(got[k]);
                        const auto& j = exhaustive.frontierCandidates.at(all[k]);
                        const auto& a = sc.lookaheadScores.at(got[k]);
                        const auto& b = truth.at(all[k]);
                        if (i.originalIndex != j.originalIndex || i.point != j.point ||
                            i.loss != j.loss || a.loss != b.loss || a.valid != b.valid ||
                            a.selectedCurrentDirection != b.selectedCurrentDirection ||
                            a.selectedPresence != b.selectedPresence ||
                            a.modulatedPresence != b.modulatedPresence ||
                            a.cutoffPresence != b.cutoffPresence || a.sampledWidth != b.sampledWidth ||
                            a.normal != b.normal || a.normalValid != b.normalValid)
                            throw std::logic_error("best frontier mismatch");
                    }
                    struct ConeCounts {
                        std::atomic<size_t> stages{}, generated{}, possible{}, checked{};
                        ~ConeCounts() {
                            std::fprintf(stderr,"cone-checked %zu %zu %zu %zu\n",
                                stages.load(), generated.load(), possible.load(), checked.load());
                        }
                    };
                    static ConeCounts counts;
                    ++counts.stages;
                    counts.generated += evaluatedChildCandidates;
                    counts.possible += totalChildCandidates;
                    counts.checked += got.size();
