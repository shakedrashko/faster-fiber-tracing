// Transcribed field-for-field from the Paris4 recipe at villa 521da2e0.
// Use the native config default for flags absent from the Python binding.
#include "vc/fiber_tracer/FiberTrace.hpp"
#include <iostream>
#include <stdexcept>
#include <string>
namespace ft=vc::fiber_tracer;
int volume(int,char**,ft::FiberTraceConfig);
int main(int argc,char** argv) try {
    if(argc<12 || std::string(argv[1])!="volume") throw std::invalid_argument("arguments");
    ft::FiberTraceConfig c;
    c.stepVoxels=8;
    c.traceToBaseScale=2;
    c.coneAngleDegrees=25;
    c.coneAngleStepDegrees=5;
    c.coneGridSize=25;
    c.beamWidth=8;
    c.beamPruneDistanceVoxels=1;
    c.beamLookaheadSteps=2;
    c.lazyLookahead=false;
    c.lookaheadParentCap=32;
    c.lookaheadRetryParentCap=0;
    c.parallelThreads=1;
    c.smoothnessWeight=2;
    c.smoothnessNormalWeight=0.05;
    c.smoothnessTangentWeight=10;
    c.smoothnessFreeAngleDegrees=0;
    c.cumulativeSmoothnessSteps=4;
    c.cumulativeSmoothnessTangentWeight=2;
    c.initialFreeAngleDegrees=0;
    c.maxStepFactor=3;
    c.meetingAcceptMaxErrorRatio=0.1;
    c.endpointAcceptThresholdBaseVoxels=20;
    c.widthRelativeTolerance=0.3;
    c.widthCosineWeight=true;
    c.widthHardRelativeTolerance=0.2;
    c.widthReferenceMean=0;
    c.replayPresenceCutoff=0.25;
    c.replayPresenceModulated=true;
    c.replayPresenceIgnoreWidth=false;
    c.replayReverseIntervalBase=512;
    c.replayReverseToStart=true;
    c.replayReverseAllEndpoints=true;
    c.replayReverseHistorySteps=0;
    c.replayReverseDelaySteps=4;
    c.replayReverseNormalRadiusBase=20;
    c.replayReverseTangentialRadiusBase=40;
    c.replayReverseConvergenceMinBase=1024;
    c.replayReverseConvergenceDistanceBase=8;
    c.replayReverseConvergenceAngleDegrees=10;
    c.replayReverseConvergenceSteps=1;
    c.samplingWindowVoxels=64;
    if(c.preserveInitialDirection) throw std::logic_error("unexpected upstream initial direction");
    const std::string mode=argv[7];
    if(mode=="legacy")c.preserveInitialDirection=true;
    else if(mode=="main"){}
    else if(mode=="uncapped"){c.lazyLookahead=true;c.lookaheadParentCap=0;}
    else if(mode=="lazy"){c.lazyLookahead=true;}
    else if(mode=="cap64"){c.lazyLookahead=true;c.lookaheadParentCap=64;}
    else if(mode=="mini"){c.samplingWindowVoxels=24;}
    else if(mode=="mini-lazy"){c.samplingWindowVoxels=24;c.lazyLookahead=true;}
    else if(mode=="tiny"){c.samplingWindowVoxels=20;}
    else throw std::invalid_argument("mode");
    ft::validateFiberTraceConfig(c);
    return volume(argc,argv,c);
} catch(const std::exception& e) {
    std::cerr<<e.what()<<"\n";
    return 1;
}
