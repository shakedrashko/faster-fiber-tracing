// Optional benchmark instrumentation linked only to our own fixture driver.
// Count unique local Zarr chunk reads to audit sparse coverage. Never inspect
// data or paths outside the two fixture channels. Kept out of timed targets.
#include <cstdarg>
#include <cerrno>
#include <fcntl.h>
#include <string>
#include <string_view>
#include <fstream>
#include <filesystem>
#include <set>
#include <mutex>
#include <cstdlib>
namespace {
std::mutex io;
std::set<std::pair<std::string,bool>> used;
void recordFixture(const char* path, int fd){
    const std::string_view s{path};
    for(const std::string_view marker:{"original/sd2/2/0/","ct.zarr/2/"}) {
        const auto i=s.rfind(marker);
        if(i==s.npos)continue;
        const auto zyx=s.substr(i+marker.size());
        if(zyx.empty()||zyx.find_first_not_of("/0123456789")!=s.npos)continue;
        std::lock_guard<std::mutex> lock(io);
        used.emplace(std::string(s.substr(i)),fd>=0);
    }
}
int getMode(int flags,va_list args){
    return ((flags&O_CREAT)||(flags&O_TMPFILE)==O_TMPFILE)?va_arg(args,int):0;
}
}
extern "C" int __real_open(const char*,int,...);
extern "C" int __real_open64(const char*,int,...);
extern "C" int __wrap_open(const char* path,int flags,...){
    va_list ap;
    va_start(ap,flags);
    int mode=getMode(flags,ap);
    va_end(ap);
    int f=__real_open(path,flags,mode);
    int e=errno;
    if((flags&O_ACCMODE)==O_RDONLY)recordFixture(path,f);
    errno=e;
    return f;
}
extern "C" int __wrap_open64(const char* path,int flags,...){
    va_list ap;
    va_start(ap,flags);
    int mode=getMode(flags,ap);
    va_end(ap);
    int f=__real_open64(path,flags,mode);
    int e=errno;
    if((flags&O_ACCMODE)==O_RDONLY)recordFixture(path,f);
    errno=e;
    return f;
}
void reportInputs(const std::filesystem::path& dest){
    std::ofstream out(dest/"input-keys.tsv");
    std::lock_guard<std::mutex> lock(io);
    for(auto& [k,ok]:used)out<<k<<'\t'<<ok<<'\n';
    if(!out)throw std::runtime_error("cannot write input audit");
}
extern "C" int __real_main(int,char**);
extern "C" int __wrap_main(int argc,char** argv) {
    const int rc=__real_main(argc,argv);
    if(rc==0 && argc>=7 && std::string_view(argv[1])=="volume") reportInputs(argv[6]);
    return rc;
}
