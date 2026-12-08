cmake_minimum_required(VERSION 3.20)
project(Paladini_19.0.0_Fiesta)

set(CMAKE_CXX_STANDARD 20)

# ############################################################################
# # ENGINE LIBRARY
# # Create a library that contains all the core engine logic.
# # Both the main executable and the tests will use this.
# ############################################################################
add_library(
        santorini_engine
        src/board.cpp
        src/moves.cpp
)

# ############################################################################
# # MAIN EXECUTABLE
# # This is your main application.
# ############################################################################
function(add_dusk_build target multiplier_tenths)
    add_executable(${target} src/main.cpp src/board.cpp src/moves.cpp)
    target_compile_definitions(${target} PRIVATE DUSK_NEXT_DEPTH_TENTHS=${multiplier_tenths})
endfunction()

add_dusk_build(Paladini_18.0.0_Laber 15)
add_dusk_build(Paladini_18.0.1_Laber 15)
add_dusk_build(Paladini_19.0.0_Fiesta 15)
add_dusk_build(Paladini_20.4.1_Wit 15)
# Kimura: Solar without null-move pruning (search.h NULL_MODE 1). 15.0.1 adds the new Apollo
# (no swapping up) and Hermes (both workers walk) next to Old Apollo and Old Hermes. NULL_MODE 2/3 and
# NULL_R_BY_DEPTH are the 15.1.0-15.3.0 study builds, kept for reproduction.
# Gambit 16.0.0: per side the stronger worker counts (1+lambda) and the weaker (1-lambda), lambda 0.15.
# Fury 17.0.0: a Pan worker scores 200 * n^1.15 for its n drop squares (empty neighbours >= 2 levels below).
# Laber 18.0.1 (on Fury 17.0.0): Apollo gets 75% of the best favorable swap gap in static eval (source default);
# 18.0.0 was the 50% study build.
target_compile_definitions(Paladini_18.0.0_Laber PRIVATE NULL_MODE=1 FURY_APOLLO_SWAP_PERCENT=50)
target_compile_definitions(Paladini_18.0.1_Laber PRIVATE NULL_MODE=1 FURY_APOLLO_SWAP_PERCENT=75 SEMI_TRAP_DEFAULT_OFF=1)
# Fiesta 19.0.0 (on Laber 18.0.1): a worker walled in partly by enemy workers keeps 50% of its score (source default).
target_compile_definitions(Paladini_19.0.0_Fiesta PRIVATE NULL_MODE=1)
# Wit 20.4.1 (on Fiesta 19.0.0): fitted move ordering at full-width nodes of depth 4+, one merged list (source default).
target_compile_definitions(Paladini_20.4.1_Wit PRIVATE NULL_MODE=1)

# ############################################################################
# # TESTING
# ############################################################################
enable_testing()

# Add the googletest subdirectory (assuming it's in extern/googletest)
add_subdirectory(extern/googletest)

# Create an executable for your tests.
add_executable(
        run_tests
        tests/test_parsing.cpp
        tests/test_general_rules.cpp
        tests/test_hashing.cpp
        tests/test_validation.cpp
        tests/godSpecific/test_apollo.cpp
        tests/godSpecific/test_artemis.cpp
        tests/godSpecific/test_athena.cpp
        tests/godSpecific/test_atlas.cpp
        tests/godSpecific/test_demeter.cpp
        tests/godSpecific/test_hephaestus.cpp
        tests/godSpecific/test_hermes.cpp
        tests/godSpecific/test_minotaur.cpp
        tests/godSpecific/test_pan.cpp
        tests/godSpecific/test_prometheus.cpp
        tests/test_unmake_move_tests.cpp
        tests/test_transposition_table.cpp
        tests/test_evaluation.cpp
        tests/test_climber_quiet.cpp
)

# Link the test executable against both gtest and your engine library.
target_link_libraries(
        run_tests
        PRIVATE
        gtest_main
        santorini_engine
)

# Discover and add the tests to the CTest runner.
include(GoogleTest)
gtest_discover_tests(run_tests)
