# Third-party components

## Noto Sans CJK SC

- Source: <https://github.com/notofonts/noto-cjk>
- Distributed under the SIL Open Font License 1.1; the license text is kept at
  `assets/fonts/OFL.txt`.
- The Regular and Bold OpenType files are loaded privately for this application;
  they are not installed system-wide.

## Qt for Python / PySide6 and Shiboken6

- Source: <https://code.qt.io/cgit/pyside/pyside-setup.git/>
- The Python bindings are distributed under the GNU LGPL v3, GNU GPL v3, or a
  commercial Qt license. This project uses the LGPL option.
- The portable package includes the complete LGPL v3 text at
  `licenses/redistribution/LGPL-3.0.txt`, keeps wheel-provided notices under
  `licenses/python_packages/`, and does not statically link or modify Qt.

## VTK

- Source: <https://gitlab.kitware.com/vtk/vtk>
- VTK is distributed under the BSD 3-Clause license.
- The wheel license is included under `licenses/python_packages/vtk/LICENSE`.

## SU2 8.5.0

- Upstream: <https://github.com/su2code/SU2/tree/v8.5.0>. GNU LGPL 2.1 text is included with the portable package.
- The Windows serial solver build uses upstream V8.5.0 and the compiler-compatibility changes in `packaging/licenses/SU2-8.5.0-build.patch`.

## Gmsh 4.15.2

- Gmsh is distributed under GPL version 2 or later with the upstream linking exception. The original source package, license, and build instructions are available from the [Gmsh project](https://gmsh.info/src/gmsh-4.15.2-source.tgz).
