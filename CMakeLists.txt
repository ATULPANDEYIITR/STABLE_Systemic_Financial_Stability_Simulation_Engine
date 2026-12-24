cmake_minimum_required(VERSION 3.20)

project(STABLE_Systemic_Financial_Stability_Simulation_Engine VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(stable_cpp cpp/src/engine.cpp)
target_include_directories(stable_cpp PUBLIC cpp/include)
target_compile_options(stable_cpp PRIVATE
    $<$<CXX_COMPILER_ID:GNU,Clang>:-Wall;-Wextra;-Wpedantic;-Wconversion>
)

add_executable(stable-cpp main.cpp)
target_link_libraries(stable-cpp PRIVATE stable_cpp)

include(CTest)
if(BUILD_TESTING)
    add_executable(stable-cpp-tests cpp/tests/test_engine.cpp)
    target_link_libraries(stable-cpp-tests PRIVATE stable_cpp)
    add_test(NAME stable-cpp-tests COMMAND stable-cpp-tests)
endif()
