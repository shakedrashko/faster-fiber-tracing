cmake_minimum_required(VERSION 3.28)
project(paris_stream_pairs LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(CMAKE_CXX_SCAN_FOR_MODULES OFF)
find_package(OpenMP REQUIRED)
set(VC ${VILLA}/volume-cartographer/core)
set(R ${READER})
set(C ${SHADOW}/volume-cartographer/core)
add_compile_options(-ffunction-sections -fdata-sections)
add_link_options(-Wl,--gc-sections)
add_library(support OBJECT
    ${VC}/src/lasagna/ChannelSampler.cpp
    ${VC}/src/lasagna/Manifest.cpp
    ${VC}/src/lasagna/Dataset.cpp
    ${VC}/src/lasagna/LasagnaNormalSampler.cpp
    ${VC}/src/RemoteCacheSettings.cpp
    ${VC}/src/Logging.cpp
    ${VC}/src/CudaSampling.cpp
    ${VC}/src/Volume.cpp
    ${VC}/src/LoadJson.cpp
    ${VC}/src/RemoteUrl.cpp
    ${VC}/src/fiber_tracer/FiberVolumeCoverage.cpp
    ${VC}/src/fiber_tracer/FiberReverseConsistency.cpp
    ${VC}/src/fiber_tracer/FiberReplayMetric.cpp
    ${VC}/src/fiber_tracer/PolylineGeometry.cpp
    native_run.cpp)
target_include_directories(support PUBLIC ${VC}/include ${VILLA}/vc_reader/include ${R}/include)
target_include_directories(support SYSTEM PUBLIC /usr/include/opencv4 /usr/include/concurrentqueue
    ${DELTA}/include ${VILLA}/vc_reader/third_party/volcomp ${VILLA}/vc_object_store/include)
target_link_libraries(support PUBLIC OpenMP::OpenMP_CXX)

# Compile unmodified support objects once. In the tracer, include the matching tensor header first.
add_library(small OBJECT driver.cpp)
add_library(long OBJECT slab.cpp)
add_library(instrument OBJECT audit.cpp)
foreach(obj small long)
    target_link_libraries(${obj} PRIVATE support)
endforeach()
foreach(name reference candidate)
    if(name STREQUAL "reference")
        set(src ${VC})
    else()
        set(src ${C})
    endif()
    add_library(${name} OBJECT
        ${src}/src/fiber_tracer/FiberTrace.cpp
        ${src}/src/fiber_tracer/FiberChunkTensor.cpp
        ${VC}/src/fiber_tracer/FiberChunkTrace.cpp)
    target_include_directories(${name} BEFORE PRIVATE ${src}/include)
    target_link_libraries(${name} PRIVATE support)
    add_library(${name}_normal OBJECT ${VC}/src/fiber_tracer/FiberStreamVolume.cpp)
    add_library(${name}_ordered OBJECT ${C}/src/fiber_tracer/FiberStreamVolume.cpp)
    foreach(target ${name}_normal ${name}_ordered)
        target_include_directories(${target} BEFORE PRIVATE ${src}/include)
        target_link_libraries(${target} PRIVATE support)
    endforeach()
    foreach(harness small long)
        foreach(check plain probe policy)
            if(check STREQUAL "policy")
                if(harness STREQUAL "long")
                    continue()
                endif()
                set(stream ordered)
            else()
                set(stream normal)
            endif()
            set(bin ${harness}_${name}_${check})
            add_executable(${bin} $<TARGET_OBJECTS:${harness}> $<TARGET_OBJECTS:${name}_${stream}> $<TARGET_OBJECTS:${name}>)
            if(check STREQUAL "probe")
                target_sources(${bin} PRIVATE $<TARGET_OBJECTS:instrument>)
                target_link_options(${bin} PRIVATE -Wl,--wrap=open -Wl,--wrap=open64 -Wl,--wrap=main)
            endif()
            set_target_properties(${bin} PROPERTIES LINKER_LANGUAGE CXX)
            target_link_libraries(${bin} PRIVATE support
               ${R}/libvc_reader_native.a ${R}/libvc_reader_thinning.a
               blosc blosc2 zstd lz4 xxhash ${R}/_deps/vc_delta3d-build/libvc_delta3d.a
               ${R}/third_party/volcomp/libvc_reader_volcomp.a m ${R}/libvc_reader_catalog.a
               curl sqlite3 ${R}/libvc_reader_sftp.a tiff png z jpeg opencv_core)
        endforeach()
    endforeach()
endforeach()
