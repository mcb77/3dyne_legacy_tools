#-------------------------------------------------------------------------------
# 3dyne Legacy Tools GPL Source Code
# 
# Copyright (C) 1996-2012 Matthias C. Berger & Simon Berger.
# 
# This file is part of the 3dyne Legacy Tools GPL Source Code ("3dyne Legacy
# Tools Source Code").
#   
# 3dyne Legacy Tools Source Code is free software: you can redistribute it
# and/or modify it under the terms of the GNU General Public License as
# published by the Free Software Foundation, either version 3 of the License,
# or (at your option) any later version.
# 
# 3dyne Legacy Tools Source Code is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General
# Public License for more details.
# 
# You should have received a copy of the GNU General Public License along with
# 3dyne Legacy Tools Source Code.  If not, see <http://www.gnu.org/licenses/>.
# 
# In addition, the 3dyne Legacy Tools Source Code is also subject to certain
# additional terms. You should have received a copy of these additional terms
# immediately following the terms and conditions of the GNU General Public
# License which accompanied the 3dyne Legacy Tools Source Code.
# 
# Contributors:
#     Matthias C. Berger (mcb77@gmx.de) - initial API and implementation
#     Simon Berger (simberger@gmail.com) - initial API and implementation
#-------------------------------------------------------------------------------
cmake_minimum_required(VERSION 3.16)
if(POLICY CMP0100)
    cmake_policy(SET CMP0100 NEW)
endif()

find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets HINTS /opt/sbg/qt/x86_64/custom/6.11.1)

set(CMAKE_AUTOMOC ON)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include_directories(
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_BINARY_DIR}
    ${GS_UPI_INCLUDE}
)

set(WIRED_MOC_HEADERS
    Wired.hh
    XZView.hh
    YView.hh
    CameraView.hh
    TexBrowser.hh
    MoveTool.hh
    ClipperTool.hh
    ATBrowser.hh
    BrushEdit.hh
    ATEdit.hh
)

set(WIRED_SRCS
    Wired.cc
    XZView.cc
    YView.cc
    CameraView.cc
    WWM.cc
    TexBrowser.cc
    MoveTool.cc
    ClipperTool.cc
    ATBrowser.cc
    brush.c
    render.c
    texture.c
    archetype.c
    draw_portal.cc
    BrushEdit.cc
    Customize.cc
    EditAble.cc
    TestBox.cc
    CtrlPoint.cc
    shock.c
    lib_mesh.c
    CSurface.cc
    Draw3d.cc
    CPoly.cc
    ATEdit.cc
    TexRes.cc
)

add_executable(wired WIN32 ${WIRED_SRCS} ${WIRED_MOC_HEADERS})

target_compile_options(wired PRIVATE $<$<COMPILE_LANGUAGE:CXX>:-Wall>)
target_link_libraries(wired PRIVATE Qt6::Core Qt6::Gui Qt6::Widgets gs_upi m)

install(TARGETS wired RUNTIME DESTINATION bin)
