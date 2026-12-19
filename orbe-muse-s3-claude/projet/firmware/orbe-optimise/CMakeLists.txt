cmake_minimum_required(VERSION 3.16)
project(orbe_optimise LANGUAGES C CXX)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "" FORCE)
endif()

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# -ffp-contract=off : pas de FMA implicite, pour que le portage C++ reste
# bit a bit identique a l'original C compile avec les memes options.
add_compile_options(-Wall -Wextra -Werror -ffp-contract=off)

add_library(orbe_engine STATIC engine/orbe_engine.cpp)
target_include_directories(orbe_engine PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/engine)

add_library(orbe_app STATIC app/orbe_app.cpp)
target_link_libraries(orbe_app PUBLIC orbe_engine)
target_include_directories(orbe_app PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/app)

add_library(orbe_hfp STATIC drivers/hfp/hfp_ag.c)
target_include_directories(orbe_hfp PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/drivers/hfp)

enable_testing()

add_executable(test_hfp_state tests/test_hfp_state.c tests/mock_hfp_platform.c)
target_link_libraries(test_hfp_state PRIVATE orbe_hfp)
add_test(NAME hfp_state COMMAND test_hfp_state)

add_executable(test_engine_equiv tests/test_engine_equiv.cpp tests/orig_core.c)
target_link_libraries(test_engine_equiv PRIVATE orbe_engine m)
add_test(NAME engine_equiv COMMAND test_engine_equiv)

add_executable(test_world_equiv tests/test_world_equiv.cpp tests/orig_world_core.c)
target_link_libraries(test_world_equiv PRIVATE orbe_engine m)
add_test(NAME world_equiv COMMAND test_world_equiv)

add_executable(test_forecast_equiv tests/test_forecast_equiv.cpp tests/orig_forecast_core.c)
target_link_libraries(test_forecast_equiv PRIVATE orbe_engine m)
add_test(NAME forecast_equiv COMMAND test_forecast_equiv)

add_executable(test_budget tests/test_budget.cpp)
target_link_libraries(test_budget PRIVATE orbe_engine)
add_test(NAME budget COMMAND test_budget)

add_executable(test_app tests/test_app.cpp)
target_link_libraries(test_app PRIVATE orbe_app)
add_test(NAME app COMMAND test_app)

add_executable(bench_engine tests/bench_engine.cpp tests/orig_core.c)
target_link_libraries(bench_engine PRIVATE orbe_engine m)
add_test(NAME bench_engine COMMAND bench_engine)

# Les tests utilisent assert() : garder les assertions actives en Release.
foreach(t test_hfp_state test_engine_equiv test_world_equiv test_forecast_equiv test_budget test_app)
  target_compile_options(${t} PRIVATE -UNDEBUG)
endforeach()

# Verification de compilation de l'adaptateur ESP-IDF contre les deux API :
#   - host_stubs (API historique IDF <= 5.4) ;
#   - tests/idf_v603_stub (signatures publiques ESP-IDF 6.0.3, Voice over HCI).
set(ORBE_HOST_STUBS "${CMAKE_CURRENT_SOURCE_DIR}/../m5stick-plus2/bluetooth/host_stubs")
if(EXISTS "${ORBE_HOST_STUBS}/esp_hf_ag_api.h")
  add_test(NAME adapter_stub_old
    COMMAND ${CMAKE_C_COMPILER} -std=c11 -Wall -Wextra -Werror -DESP_PLATFORM
            -I "${ORBE_HOST_STUBS}" -I "${CMAKE_CURRENT_SOURCE_DIR}/drivers/hfp"
            -c "${CMAKE_CURRENT_SOURCE_DIR}/drivers/hfp/hfp_platform_esp.c"
            -o "${CMAKE_CURRENT_BINARY_DIR}/hfp_platform_esp_old.obj")
  add_test(NAME adapter_idf_v603
    COMMAND ${CMAKE_C_COMPILER} -std=c11 -Wall -Wextra -Werror -DESP_PLATFORM
            -I "${CMAKE_CURRENT_SOURCE_DIR}/tests/idf_v603_stub"
            -I "${ORBE_HOST_STUBS}" -I "${CMAKE_CURRENT_SOURCE_DIR}/drivers/hfp"
            -c "${CMAKE_CURRENT_SOURCE_DIR}/drivers/hfp/hfp_platform_esp.c"
            -o "${CMAKE_CURRENT_BINARY_DIR}/hfp_platform_esp_v6.obj")
endif()
