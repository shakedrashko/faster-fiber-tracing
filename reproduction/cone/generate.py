"""Build an optional cone-on-demand variant from the pinned paired run source."""
from pathlib import Path as P
import hashlib,json,sys,difflib
here=P(__file__).resolve().parent
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
def make(s):
    s=replace(s,'''    FiberTraceProfile* profile)
{
    if (beams.empty() || tasks.size() % beams.size() != 0 ||''','''    FiberTraceProfile* profile,
    const std::vector<ConeOffset>* deferred = nullptr,
    float step = 0.f)
{
    if (beams.empty() || tasks.size() % beams.size() != 0 ||''')
    s=replace(s,'''    const size_t perBeam = tasks.size() / beams.size();
    const size_t keep = static_cast<size_t>(cfg.beamWidth);''','''    const size_t perBeam = deferred ? std::max<size_t>(1, deferred->size())
                                    : tasks.size() / beams.size();
    const size_t keep = static_cast<size_t>(cfg.beamWidth);''')
    s=replace(s,'''            const size_t first = parent * perBeam;
            const float alignment = traceClampedPositiveDot(''','''            size_t first = parent * perBeam;
            if (deferred) {
                // These references alias the scratch arrays. No references to
                // individual elements survive a resize. Pending entries use indices.
                first = tasks.size();
                scratch.tasks.resize(first + perBeam);
                scratch.candidatePoints.resize(first + perBeam);
                fillCandidateTasksForBeam(scratch.tasks.data() + first,
                    scratch.candidatePoints.data() + first, beams, parent, *deferred, step);
            }
            const float alignment = traceClampedPositiveDot(''')
    s=replace(s,'''                score, *output.targetPlanes, output.acceptThresholdVoxels, i);
            if (!candidate.valid)''','''                score, *output.targetPlanes, output.acceptThresholdVoxels,
                deferred ? size_t(task.beamIndex) * perBeam + i % perBeam : i);
            if (!candidate.valid)''')
    marker='[[nodiscard]] const std::vector<CandidateScore>& scoreCandidateTasks('
    s=replace(s,marker,'''// A dense window is normally selected from *every* child, even if its
// parent will later be skipped. Defer construction only when an enclosing
// box proves that all those children fit the window already in use.
bool existingWindowCoversCones(
    const FiberPredictionSource& predictions,
    const vc::lasagna::NormalSampler* normals,
    const std::vector<BeamState>& parents,
    const detail::FiberChunkTensor& tensor,
    const FiberTraceConfig& cfg, float step)
{
    if (parents.empty() || parents.size() > std::numeric_limits<uint32_t>::max() ||
        cfg.samplingWindowVoxels < 5 || cfg.parallelThreads != 1 ||
        cfg.embeddingWeight != 0 || !(step > 0 && step < 100000.f))
        return false;
    const auto* field = dynamic_cast<const FiberPredictionField*>(&predictions);
    const auto* sampler = dynamic_cast<const vc::lasagna::LasagnaNormalSampler*>(normals);
    if (!field || !sampler || !field->supportsDenseSampling(*sampler))
        return false;
    const double spacing = sampler->regionChannels()[0].spacing;
    if (!(spacing > 0 && std::isfinite(spacing))) return false;
    cv::Vec3d lo = toVec3d(beamEndpoint(parents.front())), hi = lo;
    for (const auto& b : parents) {
        const auto p = beamEndpoint(b);
        for (int a = 0; a < 3; ++a) {
            if (!(std::abs(double(p[a])) < 1000000.)) return false;
            lo[a] = std::min(lo[a], double(p[a]));
            hi[a] = std::max(hi[a], double(p[a]));
        }
    }
    // Every offset is normalized by fillCandidateTasksForBeam. Include
    // ample slack for normalization, multiplication and float addition.
    const double pad = double(step) * 1.001 + 1.;
    for (int a = 0; a < 3; ++a) {
        const double left = (lo[a] - pad) / spacing;
        const double right = (hi[a] + pad) / spacing;
        if (!(left >= tensor.origin()[a] + 1 &&
              right <= tensor.origin()[a] + tensor.shape()[a] - 2 &&
              right - left <= cfg.samplingWindowVoxels - 4))
            return false;
    }
    return true;
}

'''+marker)
    tag='''            if (lazyFinalGeneration) {
                const LazyLookaheadEvaluation evaluation ='''
    replacement='''            const size_t siblings = std::max<size_t>(1,generationOffsets.size());
            const size_t theoretical = expanded.size() * siblings;
            bool deferred = false;
            if (!lazyFinalGeneration && finalLookaheadGeneration && advanced > 0 &&
                !targetPlanes.count && theoretical >= 128 && scoringScratch.samplingWindow &&
                existingWindowCoversCones(predictions, normalSampler, expanded,
                    *scoringScratch.samplingWindow, request.config, generationStep)) {
                auto& sc = scoringScratch;
                sc.tasks.clear();
                sc.candidatePoints.clear();
                sc.frontierCandidates.clear();
                FrontierScoreOutput 
                    view{&sc.frontierCandidates, &targetPlanes, acceptThresholdVoxels, nullptr, 0};
                deferred = scoreBoundedFrontier(*sc.samplingWindow, expanded,
                    sc.tasks, sc.candidatePoints, request.config, view, sc, profile,
                    &generationOffsets, generationStep);
                if (deferred) {
                    tasksPtr = &sc.lookaheadTasks;
                    scoresPtr = &sc.lookaheadScores;
                    evaluatedChildCandidates = sc.tasks.size();
                    totalChildCandidates = theoretical;
                    evaluatedParents = evaluatedChildCandidates / siblings;
                    if (profile) {
                        profile->candidateTasks += evaluatedChildCandidates;
                        ++profile->candidateDepth2Batches;
                        profile->candidateDepth2Points += evaluatedChildCandidates;
                        profile->candidateDepth2BatchSizes.push_back(evaluatedChildCandidates);
                    }
                    // CONE_VALIDATION
                }
            }
            if (deferred) {
                // The compact score and task arrays are ready.
            } else if (lazyFinalGeneration) {
                const LazyLookaheadEvaluation evaluation ='''.replace('FrontierScoreOutput \n','FrontierScoreOutput\n')
    return replace(s,tag,replacement)
def generate(original,baseline,folder):
    assert sha(original)=='ad3b61b24fa6c3f5669acb30f8d150ce0897986239882c31d20c940e474b71ae'
    assert sha(baseline)=='f97b1ede8be40530f293856004a3770a672320cad2db804815f03d9ee28da30c'
    updated=make(baseline.read_text())
    folder.mkdir(exist_ok=True)
    token='                    // CONE_VALIDATION\n'
    for filename,checks in [('FiberTrace.cpp',''),('TestCones.cpp',(here/'validate.inc').read_text())]:
        src=replace(updated,token,checks)
        p=folder/filename
        if p.exists():assert p.read_text()==src
        else:p.write_text(src)
    path='volume-cartographer/core/src/fiber_tracer/FiberTrace.cpp'
    for suffix,f in [('from-base',original),('incremental',baseline)]:
        patch=difflib.unified_diff(f.read_text().splitlines(True),(folder/'FiberTrace.cpp').read_text().splitlines(True),'a/'+path,'b/'+path)
        (folder/(suffix+'.patch')).write_text(''.join(patch))
if __name__=='__main__':generate(*map(P,sys.argv[1:]))
