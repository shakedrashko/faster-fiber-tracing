// Integration harness. It calls the original single-process native stream, including
// automatic seed finding, reverse checks, ownership, CT tests and packed output.
#include "vc/fiber_tracer/FiberStreamVolume.hpp"
#include "vc/fiber_tracer/detail/FiberPackedStorage.hpp"
#include "vc/lasagna/Dataset.hpp"
#include "vc/lasagna/LasagnaNormalSampler.hpp"
#include "vc/core/types/Volume.hpp"
#include <nlohmann/json.hpp>
#include <atomic>
#include <sys/resource.h>
#include <iostream>
#include <fstream>
#include <filesystem>
#include <cmath>
#include <map>

namespace ft=vc::fiber_tracer;
namespace fs=std::filesystem;
using nlohmann::json;
namespace {
void require(bool ok,const char* text){if(!ok)throw std::runtime_error(text);}
}
#ifdef OBSERVE_KEYS
void reportInputs(const std::filesystem::path&);
#endif
int volume(int argc,char** argv,ft::FiberTraceConfig cfg) {
    require(argc>=7,"usage: volume site core maximum tile_code dir [mode] [active] [reverse]");
    const std::string site=argv[2];
    const int core=std::stoi(argv[3]),length=std::stoi(argv[4]),tileCode=std::stoi(argv[5]);
    const fs::path dest=argv[6];
    const int active=argc>8?std::stoi(argv[8]):8;
    const bool reverse=argc>9?std::stoi(argv[9])!=0:true;
    require(active>=1&&active<=128,"active too large");
    require(!fs::exists(dest),"new output directory expected");
    require(core==512&&length==64000,"bad bounds");
    const int workers=argc>10?std::stoi(argv[10]):1;
    require(workers==1||workers==2,"worker count");
    const auto s=json::parse(std::ifstream("start.json")).at("sites").at(site);
    require(tileCode==s.at("code").get<int>(),"invalid tile");
    const auto center=s.at("center").get<std::array<int,3>>();
    const auto key=s.at("key").get<std::array<int,3>>();
    std::array<int,3> lo=center,hi=center;
    for(int j=0;j<3;++j){
        require(center[j]==key[j]*512+256,"invalid coordinates");
        lo[j]-=1280;hi[j]+=1280;
    }
    if (site=="east") {lo[2]=19000;hi[2]=21000;}
    else {require(site=="north","unknown region");}
    std::vector<std::array<int,3>> tiles{key};
    auto data=vc::lasagna::LasagnaDataset::open("original/.zattrs").atWorkingScale(2);
    ft::FiberPredictionFieldOptions setup;setup.enableWidth=true;
    ft::FiberPredictionField field(data,setup);
    // Match vc.fiber_trace.open_fiber_normal_sampler. PHercParis4's
    // packed order is presence, nx, ny, width, sheet_nx, sheet_ny.
    const auto sheetDataset=vc::lasagna::fiberSheetNormalDataset(data);
    vc::lasagna::LasagnaNormalSampler normals(sheetDataset);
    const auto bindings=normals.regionChannels();
    if(bindings[1].channelIndex!=4 || bindings[2].channelIndex!=5)
        throw std::runtime_error("unexpected sheet normal channels");
    require(field.supportsDenseSampling(normals),"missing sampling window");
    ft::FiberChunkTraceConfig chunks;
    chunks.coreBase=core;
    chunks.haloBase=64;
    chunks.conflictNormalBase=10;
    chunks.conflictTangentBase=20;
    json settings={{"box_base_xyz",json::array({lo,hi})},{"ct_locator",fs::absolute("ct.zarr").string()},{"ct_level",2},
        {"workers",workers},{"active_fibers",active},{"seed_workers",1},{"max_open",1},{"admit_batch",16},
        {"reverse_consistency",reverse},{"policy_grid_base",8},{"decision_base",64},{"maximum_base",length}};
    std::atomic_bool cancel{false};
    auto result=ft::runFiberStreamVolume(field,normals,cfg,chunks,settings,tiles,dest,cancel);
    require(result.at("complete")&&result.at("finished_tiles")==tiles.size(),"unfinished stream");
    size_t pages=0,records=0,vertices=0;
    double furthest=0,extentPolyline=0;
    for(const auto& entry:fs::directory_iterator(dest/"tiles")) {
        ++pages;
        const auto page=ft::detail::readFiberPacked(entry.path());
        require(page.at("version")==2&&page.at("attribute_schema_version")==1,"wrong page format");
        for(const auto& p:page.at("pieces")){
            ++records;
            require(p.contains("links")&&p.contains("fiber_attributes")&&p.at("points_base").size()>=48,"invalid geometry");
            double arc=0;
            std::array<double,3> prev{};
            bool first=true;
            for(const auto& q:p.at("points_base")){
                std::array<double,3> now=q.get<std::array<double,3>>();
                if(!first)arc+=std::hypot(now[0]-prev[0],now[1]-prev[1],now[2]-prev[2]);
                prev=now;
                first=false;
                ++vertices;
                for(int a=0;a<3;++a){
                    double d=std::abs(q.at(a).get<double>()-center[a]);
                    require(std::isfinite(d)&&d<=1440.001,"outside local window");
                    furthest=std::max(furthest,d);
                }
            }
            extentPolyline=std::max(extentPolyline,arc);
        }
    }
#ifdef OBSERVE_KEYS
    reportInputs(dest);
#endif
    require(pages==tiles.size()&&records==result.at("pieces").get<size_t>(),"re-read failed");
    rusage usage{};
    require(getrusage(RUSAGE_SELF,&usage)==0,"resource usage");
    std::ofstream(dest/"peak-kib")<<usage.ru_maxrss<<"\n";
    std::ofstream(dest/"checked.json")<<json{{"tiles",tiles},{"records",records},{"vertices",vertices},{"extent",furthest},{"longest_arc",extentPolyline},
        {"config",settings},{"sampling_window",cfg.samplingWindowVoxels},{"lazy",cfg.lazyLookahead},{"limit",cfg.lookaheadParentCap}}.dump(1);
    return 0;
}
