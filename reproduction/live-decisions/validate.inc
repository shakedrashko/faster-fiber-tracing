                // Paired replay on the same expanded states and the same CT window.
                if (finalLookaheadGeneration) {
                    struct Totals {
                        std::atomic<size_t> ordinary{}, bounded{}, possible{}, compact{}, wins{}, frontless{};
                        ~Totals() {
                            std::fprintf(stderr,"replayed %zu %zu %zu %zu %zu %zu %zu\n",
                                ordinary.load(),bounded.load(),possible.load(),compact.load(),
                                wins.load(),frontless.load(),pairedDense.load());
                        }
                    };
                    static Totals totals;
                    if (scoresPtr != &scoringScratch.lookaheadScores) {
                        ++totals.ordinary;
                    } else {
                        auto& sc=scoringScratch;
                        const auto n=sc.tasks.size();
                        CandidateScoringScratch full;
                        full.frontierCandidates.resize(n);
                        FrontierScoreOutput out{&full.frontierCandidates,&targetPlanes,
                            acceptThresholdVoxels,nullptr,0};
                        full.samplingWindow=std::move(sc.samplingWindow);
                        FiberTraceProfile detail{};
                        const auto& truth=scoreOriginalTasks(
                            predictions,normalSampler,expanded,sc.tasks,sc.candidatePoints,
                            request.config,advanced+1,{},&out,full,&detail);
                        if (!full.samplingWindow || detail.samplingWindowLoads ||
                            detail.samplingWindowFallbacks || truth.size()!=n ||
                            full.frontierCandidates.size()!=n)
                            throw std::logic_error("replay window or result error");
                        sc.samplingWindow=std::move(full.samplingWindow);
                        if (sc.frontierCandidates.size()!=sc.lookaheadScores.size() ||
                            sc.frontierCandidates.size()!=sc.lookaheadTasks.size())
                            throw std::logic_error("inconsistent retained arrays");
                        for (size_t t=0;t<sc.frontierCandidates.size();++t) {
                            const auto& p=sc.frontierCandidates.at(t);
                            const auto k=p.originalIndex;
                            const auto& v=full.frontierCandidates.at(k);
                            const auto& a=sc.lookaheadScores.at(t);
                            const auto& b=truth.at(k);
                            const auto& c=sc.lookaheadTasks.at(t);
                            const auto& d=sc.tasks.at(k);
                            if (c.beamIndex!=d.beamIndex || c.direction!=d.direction ||
                                k!=v.originalIndex || p.point!=v.point || p.loss!=v.loss ||
                                p.depth!=v.depth || p.reached!=v.reached || p.valid!=v.valid ||
                                p.crossedTargetPlaneMask!=v.crossedTargetPlaneMask ||
                                p.targetPlaneCrossings!=v.targetPlaneCrossings ||
                                !a.valid || !b.valid || a.loss!=b.loss ||
                                a.selectedCurrentDirection!=b.selectedCurrentDirection ||
                                a.selectedPresence!=b.selectedPresence || a.embedding!=b.embedding ||
                                a.modulatedPresence!=b.modulatedPresence || a.presenceRejected!=b.presenceRejected ||
                                a.cutoffPresence!=b.cutoffPresence || a.sampledWidth!=b.sampledWidth ||
                                a.widthRejected!=b.widthRejected || a.normal!=b.normal || a.normalValid!=b.normalValid)
                                throw std::logic_error("replay retained value differs");
                        }
                        auto winners=[&](const auto& list) {
                            return selectFrontierCandidateIndices(list,request.config.beamWidth,
                                request.config.beamPruneDistanceVoxels);
                        };
                        const auto ours=winners(sc.frontierCandidates);
                        const auto theirs=winners(full.frontierCandidates);
                        if (ours.size()!=theirs.size())throw std::logic_error("replay size");
                        for (size_t j=0;j<ours.size();++j)
                            if (sc.frontierCandidates.at(ours[j]).originalIndex!=theirs[j])
                                throw std::logic_error("replay winner order or value differs");
                        ++totals.bounded;
                        totals.possible+=n;
                        totals.compact+=sc.frontierCandidates.size();
                        totals.wins+=ours.size();
                        if (ours.empty())++totals.frontless;
                    }
                }
