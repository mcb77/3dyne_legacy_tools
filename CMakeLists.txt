cmake_minimum_required( VERSION 3.12 )
project( 3dyne_legacy_tools C CXX )

set( CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin" )

option( BUILD_WIRED2 "Build legacy Qt3 wired2 level editor" OFF )
option( BUILD_MDSUIT "Build OpenGL/GLUT mdsuit model/animation tools" ON )

add_subdirectory( gs_upi )
add_subdirectory( process3 )
add_subdirectory( util )

if( BUILD_MDSUIT )
  add_subdirectory( mdsuit )
endif()

if( BUILD_WIRED2 )
  add_subdirectory( wired2 )
endif()
