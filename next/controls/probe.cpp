// Seed a native directed trace at a published control point. The process receives no target.
#include "vc/fiber_tracer/FiberTrace.hpp"
#include "vc/fiber_tracer/detail/FiberChunkTensor.hpp"
#include "vc/lasagna/Dataset.hpp"
#include "vc/lasagna/LasagnaNormalSampler.hpp"
#include <nlohmann/json.hpp>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <chrono>
#include <cmath>
#include <ctime>
using nlohmann::json;
namespace ft=vc::fiber_tracer;
using P=cv::Vec3d;
void check(bool ok,const char* error) {if(!ok)throw std::runtime_error(error);}
P point(const json& a) {return {a.at(0).get<double>(),a.at(1).get<double>(),a.at(2).get<double>()};}
json vec(const P& a) {return {a[0],a[1],a[2]};}
int volume(int argc,char** argv,ft::FiberTraceConfig cfg) {
    check(argc==12 && std::string(argv[2])=="seeds","arguments");
    const std::filesystem::path dest=argv[6];
    check(std::filesystem::create_directory(dest),"output exists");
    const auto starts=json::parse(std::ifstream("starts.json"));
    auto data=vc::lasagna::LasagnaDataset::open("original/.zattrs").atWorkingScale(2);
    ft::FiberPredictionFieldOptions opt;opt.enableWidth=true;
    ft::FiberPredictionField field(data,opt);
    const auto sheet=vc::lasagna::fiberSheetNormalDataset(data);
    vc::lasagna::LasagnaNormalSampler normals(sheet);
    const auto bindings=normals.regionChannels();
    check(bindings[1].channelIndex==4 && bindings[2].channelIndex==5 &&
          field.supportsDenseSampling(normals),"sheet normal binding");
    cfg.preserveInitialDirection=true;
    json runs=json::array();
    for(const auto& s:starts){
        const P p=point(s.at("start"))*.5,dir=point(s.at("axis"));
        const double len=s.at("limit").get<int>()*.5;
        check(s.size()==3 && len<=272 && len>=96 && std::abs(cv::norm(dir)-1.)<1e-6,"seed");
        const P pad(4.,4.,4.);
        ft::detail::FiberChunkTensor tile(field,normals,p-pad,p+pad);
        check(std::abs(tile.spacing()-2.)<1.e-9,"pitch");
        std::vector<float> widths;
        tile.sampleWidths({cv::Vec3f(p)},widths);
        check(widths.size()==1 && std::isfinite(widths[0]) && widths[0]>=0,"width");
        cfg.initialWidthMean=widths[0];
        const auto begin=std::chrono::steady_clock::now();
        const auto init=std::clock();
        std::vector<ft::FiberTraceCommit> accepted;
        ft::FiberTraceCursor cursor(field,p,dir,len,cfg,&normals);
        int n=0;
        for(;;){
            const bool done=cursor.advance();
            auto steps=cursor.takeCommitted();
            accepted.insert(accepted.end(),steps.begin(),steps.end());
            check(++n<2000,"progress");
            if(done)break;
        }
        const auto& r=cursor.result();
        const double cpu=double(std::clock()-init)/CLOCKS_PER_SEC;
        const double wall=std::chrono::duration<double>(std::chrono::steady_clock::now()-begin).count();
        json commits=json::array(),points=json::array();
        for(const auto& a:accepted) {
            check(std::isfinite(a.loss) && std::isfinite(a.stepCost),"score");
            commits.push_back({vec(a.point*2),a.loss,a.widthMean,a.step,a.sampledWidth,
                a.modulatedPresence,a.stepCost,vec(a.normal),a.normalValid});
        }
        for(const auto& a:r.points){
            check(std::isfinite(cv::norm(a)) && cv::norm(a-p)<len+1.,"point");
            points.push_back(vec(a*2));
        }
        json result={{"points",points},{"commits",commits},{"reason",r.reason},{"length",r.reachedTraceLength*2},
             {"target",r.reachedTargetPlane},{"steps",r.steps},{"meanWidth",r.widthMean},
             {"widthCount",r.widthSamples},{"width",widths[0]},{"advances",n}};
        runs.push_back({{"result",result},{"cpu",cpu},{"wall",wall}});
    }
    json audit={{"runs",runs},{"normal_channels",{4,5}},{"preserve",cfg.preserveInitialDirection},
                {"sampling_window",cfg.samplingWindowVoxels},{"lazy",cfg.lazyLookahead},{"cap",cfg.lookaheadParentCap}};
    std::ofstream f(dest/"paths.json");
    f<<audit.dump()<<"\n";
    f.close();
    check(bool(f),"write");
    return 0;
}
