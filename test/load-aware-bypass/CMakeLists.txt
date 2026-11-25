add_executable(load-aware-bypass main.cc)
target_include_directories(load-aware-bypass PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/../spraypoint-verifier
    ${PROJECT_SOURCE_DIR}/src)
target_link_libraries(load-aware-bypass PRIVATE spraypoint-checks spraypoint)
target_compile_features(load-aware-bypass PRIVATE cxx_std_20)
