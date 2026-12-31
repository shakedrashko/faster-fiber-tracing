cmake_minimum_required(VERSION 3.28)
project(paris_stream_cli LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(CMAKE_CXX_SCAN_FOR_MODULES OFF)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_VISIBILITY_INLINES_HIDDEN ON)
find_package(Python COMPONENTS Interpreter Development.Module REQUIRED)
execute_process(COMMAND "${Python_EXECUTABLE}" -m nanobind --cmake_dir OUTPUT_VARIABLE NBDIR OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY)
list(APPEND CMAKE_PREFIX_PATH "${NBDIR}")
find_package(nanobind CONFIG REQUIRED)
set(PY ${APIS}/volume-cartographer/python/vc)
find_package(OpenMP REQUIRED)
set(VC ${VILLA}/volume-cartographer/core)
set(R ${READER})
set(C ${SHADOW}/volume-cartographer/core)
add_compile_options(-ffunction-sections -fdata-sections)
add_link_options(-Wl,--gc-sections)
add_library(support STATIC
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
    ${VC}/src/fiber_tracer/FiberCaseQueue.cpp
    ${VC}/src/fiber_tracer/FiberChunkFilter.cpp
    ${VC}/src/fiber_tracer/FiberChunkRoute.cpp
    ${VC}/src/fiber_tracer/FiberChunkGpuBridge.cpp
    ${VC}/src/fiber_tracer/FiberLiveBridge.cpp
    ${VC}/src/fiber_tracer/FiberReferenceReplayCore.cpp
    ${VC}/src/fiber_tracer/FiberEvaluation.cpp)
target_include_directories(support PUBLIC ${VC}/include ${VILLA}/vc_reader/include ${R}/include)
target_include_directories(support SYSTEM PUBLIC /usr/include/opencv4 /usr/include/concurrentqueue
    ${DELTA}/include ${VILLA}/vc_reader/third_party/volcomp ${VILLA}/vc_object_store/include)
target_link_libraries(support PUBLIC OpenMP::OpenMP_CXX)

target_link_libraries(support PUBLIC
    ${R}/libvc_reader_native.a ${R}/libvc_reader_thinning.a
    blosc blosc2 zstd lz4 xxhash ${R}/_deps/vc_delta3d-build/libvc_delta3d.a
    ${R}/third_party/volcomp/libvc_reader_volcomp.a m ${R}/libvc_reader_catalog.a
    curl sqlite3 ${R}/libvc_reader_sftp.a tiff png z jpeg opencv_core dl)

nanobind_add_module(vc_volume NOMINSIZE ${PY}/volume.cpp ${PY}/normal_sampler.cpp)
set_target_properties(vc_volume PROPERTIES OUTPUT_NAME volume LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/base/python/vc")
target_link_libraries(vc_volume PRIVATE support)

foreach(name reference candidate)
    if(name STREQUAL "reference")
        set(src ${VC})
    else()
        set(src ${C})
    endif()
    add_library(${name}_core OBJECT ${src}/src/fiber_tracer/FiberChunkTensor.cpp
        ${src}/src/fiber_tracer/FiberTrace.cpp
        ${VC}/src/fiber_tracer/FiberChunkTrace.cpp)
    target_include_directories(${name}_core BEFORE PRIVATE ${src}/include)
    target_link_libraries(${name}_core PRIVATE support)
    nanobind_add_module(${name}_module NOMINSIZE ${PY}/fiber_trace.cpp ${VC}/src/fiber_tracer/FiberStreamVolume.cpp
        $<TARGET_OBJECTS:${name}_core>)
    set_target_properties(${name}_module PROPERTIES OUTPUT_NAME fiber_trace LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/${name}/python/vc")
    target_include_directories(${name}_module BEFORE PRIVATE ${src}/include)
    target_link_libraries(${name}_module PRIVATE support)
    add_dependencies(${name}_module vc_volume)
    add_custom_command(TARGET ${name}_module POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_FILE:vc_volume> $<TARGET_FILE_DIR:${name}_module>)
endforeach()
