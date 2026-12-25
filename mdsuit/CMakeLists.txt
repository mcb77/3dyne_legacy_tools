find_package( OpenGL REQUIRED )
find_package( GLUT REQUIRED )

include_directories(
  ${GS_UPI_INCLUDE}
  ${OPENGL_INCLUDE_DIR}
  ${GLUT_INCLUDE_DIR}
)

# boned2 - skeleton & keyframe animation editor
add_executable( boned2
  boned2/main.c
  boned2/model.c
  boned2/keys.c
  boned2/modelwin.c
  boned2/keywin.c
  boned2/ipo.c
  boned2/select.c
  boned2/ipc.c
  boned2/frame.c
  boned2/gendkeys.c
)
target_include_directories( boned2 PRIVATE boned2 )
target_link_libraries( boned2 gs_upi OpenGL::GL OpenGL::GLU GLUT::GLUT m )

# placement - submodel joint placement editor
add_executable( placement
  placement/main.c
  placement/model.c
  placement/modelwin.c
  placement/select.c
  placement/discret.c
  placement/videoscape.c
)
target_include_directories( placement PRIVATE placement )
target_link_libraries( placement gs_upi OpenGL::GL OpenGL::GLU GLUT::GLUT m )

# skinned - UV texture projection & skinning editor
add_executable( skinned
  skinned/main.c
  skinned/videoscape.c
  skinned/normalize.c
  skinned/select.c
  skinned/modelwin.c
  skinned/texwin.c
  skinned/lib_gltex.c
  skinned/projection.c
)
target_include_directories( skinned PRIVATE skinned )
target_link_libraries( skinned gs_upi OpenGL::GL OpenGL::GLU GLUT::GLUT m )

# mdmove - pack moves.asc into _moves.bin + _moves.class
add_executable( mdmove move/move.c )
target_link_libraries( mdmove gs_upi m )

install( TARGETS boned2 placement skinned mdmove RUNTIME DESTINATION bin )
