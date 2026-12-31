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
int largeTile(int argc,char** argv,ft::FiberTraceConfig cfg) {
    require(argc>=7,"usage: volume site core maximum tile_code dir [mode] [active] [reverse]");
    const std::string site=argv[2];
    const int core=std::stoi(argv[3]),length=std::stoi(argv[4]),tileCode=std::stoi(argv[5]);
    const fs::path dest=argv[6];
    const int active=argc>8?std::stoi(argv[8]):8;
    const bool reverse=argc>9?std::stoi(argv[9])!=0:true;
    require(active>=1&&active<=128,"active too large");
    require(!fs::exists(dest),"new output directory expected");
    require(core==512&&length>0&&length<=384,"bad bounds");
    const int workers=argc>10?std::stoi(argv[10]):1;
    require(workers>=1&&workers<=16,"worker count");
    const auto s=json::parse(std::ifstream("wide/extended.json")).at("sites").at(site);
    require(tileCode==s.at("code").get<int>(),"invalid tile");
    const auto center=s.at("center").get<std::array<int,3>>();
    const auto key=s.at("key").get<std::array<int,3>>();
    std::array<int,3> lo=center,hi=center;
    for(int j=0;j<3;++j){
        require(center[j]==key[j]*512+256,"invalid coordinates");
        lo[j]-=640;hi[j]+=640;
    }
    std::vector<std::array<int,3>> tiles{key};
    auto data=vc::lasagna::LasagnaDataset::open("wide/original/.zattrs").atWorkingScale(2);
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
    json settings={{"box_base_xyz",json::array({lo,hi})},{"ct_locator",fs::absolute("wide/ct.zarr").string()},{"ct_level",2},
        {"workers",workers},{"active_fibers",active},{"seed_workers",1},{"max_open",1},{"admit_batch",16},
        {"reverse_consistency",reverse},{"policy_grid_base",8},{"decision_base",64},{"maximum_base",length}};
    if(std::stoi(argv[11]))settings["ordered_workers"]=true;
    if(argc>=13)settings["max_open"]=std::stoi(argv[12]);
    std::atomic_bool cancel{false};
    auto result=ft::runFiberStreamVolume(field,normals,cfg,chunks,settings,tiles,dest,cancel);
    require(result.at("complete")&&result.at("finished_tiles")==tiles.size(),"unfinished stream");
    size_t pages=0,records=0,vertices=0;
    double furthest=0;
    for(const auto& entry:fs::directory_iterator(dest/"tiles")) {
        ++pages;
        const auto page=ft::detail::readFiberPacked(entry.path());
        require(page.at("version")==2&&page.at("attribute_schema_version")==1,"wrong page format");
        for(const auto& p:page.at("pieces")){
            ++records;
            require(p.contains("links")&&p.contains("fiber_attributes")&&p.at("points_base").size()>=48,"invalid geometry");
            for(const auto& q:p.at("points_base")){
                ++vertices;
                for(int a=0;a<3;++a){
                    double d=std::abs(q.at(a).get<double>()-center[a]);
                    require(std::isfinite(d)&&d<=640.001,"outside local window");
                    furthest=std::max(furthest,d);
                }
            }
        }
    }
    require(pages==tiles.size()&&records==result.at("pieces").get<size_t>(),"re-read failed");
    rusage usage{};
    require(getrusage(RUSAGE_SELF,&usage)==0,"resource usage");
    std::ofstream(dest/"peak-kib")<<usage.ru_maxrss<<"\n";
    std::ofstream(dest/"checked.json")<<json{{"tiles",tiles},{"records",records},{"vertices",vertices},{"extent",furthest},
        {"config",settings},{"sampling_window",cfg.samplingWindowVoxels},{"lazy",cfg.lazyLookahead},{"limit",cfg.lookaheadParentCap}}.dump(1);
    return 0;
}
int smallTile(int argc,char** argv,ft::FiberTraceConfig cfg) {
    require(argc>=7,"usage: volume site core maximum tile_code dir [mode] [active] [reverse]");
    const std::string site=argv[2];
    const int core=std::stoi(argv[3]),length=std::stoi(argv[4]),tileCode=std::stoi(argv[5]);
    const fs::path dest=argv[6];
    const int active=argc>8?std::stoi(argv[8]):8;
    const bool reverse=argc>9?std::stoi(argv[9])!=0:true;
    require(active>=1&&active<=128,"active too large");
    require(!fs::exists(dest),"new output directory expected");
    require((core==64||core==128||core==32)&&length>0&&core+length<=384,"bad bounds");
    require(tileCode>=0&&tileCode<=8,"invalid key");
    const auto sites=json::parse(std::ifstream("cases.json")).at("sites");
    const auto cubes=json::parse(std::ifstream("ct-files.json")).at("sites");
    const auto& s=sites.at(site);
    require(s.at("center_xyz")==cubes.at(site).at("center_xyz"),"CT/prediction coordinates");
    const auto center=s.at("center_xyz").get<std::array<int,3>>();
    std::array<int,3> lo=center,hi=center;
    for(int j=0;j<3;++j){lo[j]-=384;hi[j]+=384;}
    std::vector<std::array<int,3>> tiles;
    for(int t=0;t<8;++t)if(tileCode==8||t==tileCode){
        std::array<int,3> q{};
        for(int a=0;a<3;++a){
            require(center[a]%core==0,"off grid");
            q[a]=center[a]/core-((t>>a)&1);
        }
        tiles.push_back(q);
    }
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
        {"workers",std::stoi(argv[10])},{"active_fibers",active},{"seed_workers",1},{"max_open",1},{"admit_batch",16},
        {"reverse_consistency",reverse},{"policy_grid_base",8},{"decision_base",64},{"maximum_base",length}};
    if(std::stoi(argv[11]))settings["ordered_workers"]=true;
    if(argc>=13)settings["max_open"]=std::stoi(argv[12]);
    std::atomic_bool cancel{false};
    auto result=ft::runFiberStreamVolume(field,normals,cfg,chunks,settings,tiles,dest,cancel);
    require(result.at("complete")&&result.at("finished_tiles")==tiles.size(),"unfinished stream");
    size_t pages=0,records=0,vertices=0;
    double furthest=0;
    for(const auto& entry:fs::directory_iterator(dest/"tiles")) {
        ++pages;
        const auto page=ft::detail::readFiberPacked(entry.path());
        require(page.at("version")==2&&page.at("attribute_schema_version")==1,"wrong page format");
        for(const auto& p:page.at("pieces")){
            ++records;
            require(p.contains("links")&&p.contains("fiber_attributes")&&p.at("points_base").size()>=48,"invalid geometry");
            for(const auto& q:p.at("points_base")){
                ++vertices;
                for(int a=0;a<3;++a){
                    double d=std::abs(q.at(a).get<double>()-center[a]);
                    require(std::isfinite(d)&&d<=384.001,"outside local window");
                    furthest=std::max(furthest,d);
                }
            }
        }
    }
    require(pages==tiles.size()&&records==result.at("pieces").get<size_t>(),"re-read failed");
    std::ofstream(dest/"checked.json")<<json{{"tiles",tiles},{"records",records},{"vertices",vertices},{"extent",furthest},
        {"config",settings},{"sampling_window",cfg.samplingWindowVoxels},{"lazy",cfg.lazyLookahead},{"limit",cfg.lookaheadParentCap}}.dump(1);
    return 0;
}

int volume(int argc,char** argv,ft::FiberTraceConfig cfg) {
    require(argc>=12,"missing worker count or policy");
    const int threads=std::stoi(argv[10]);
    require(threads>=1 && threads<=16,"invalid workers");
    return std::stoi(argv[3])==512 ? largeTile(argc,argv,cfg) : smallTile(argc,argv,cfg);
}
