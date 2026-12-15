#!/usr/bin/env bash
# Ubuntu 22.04 / CPython 3.10 / ARM64, pinned to the 1.14.1 source layout.
set -euo pipefail
cd "$(dirname "$0")"
D=$PWD
source .bdsf/bin/activate
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
if [[ -n ${BDSF_ARCHIVE:-} ]]; then
  cp "$BDSF_ARCHIVE" bdsf.tar.gz
else
  curl -fsSL --retry 4 -o bdsf.tar.gz https://files.pythonhosted.org/packages/source/b/bdsf/bdsf-1.14.1.tar.gz
fi
echo '8d5113fecca19bb9f02a1a3e17aeb8f2d22c712cac9504e44271c4071f5434d2  bdsf.tar.gz' | sha256sum -c -
tar -xzf bdsf.tar.gz
usr=${ARM_USR:-/usr}
lib=$usr/lib/aarch64-linux-gnu
export LD_LIBRARY_PATH="$lib:${LD_LIBRARY_PATH:-}"
export PATH="$usr/bin:$PATH"
export COMPILER_PATH="/usr/lib/gcc/aarch64-linux-gnu/11:$usr/lib/gcc/aarch64-linux-gnu/11"
export LIBRARY_PATH="$lib"
export CPLUS_INCLUDE_PATH="$usr/include:$usr/include/python3.10:$usr/include/aarch64-linux-gnu/python3.10:$(python -c 'import numpy; print(numpy.get_include())')"
export C_INCLUDE_PATH="$CPLUS_INCLUDE_PATH"
export FC=gfortran-11
export LDFLAGS="-B/usr/lib/gcc/aarch64-linux-gnu/11/ -Wl,-rpath,$D/.bdsf/lib/python3.10/site-packages/bdsf/arm_lib"
cd bdsf-1.14.1
site=$D/.bdsf/lib/python3.10/site-packages
mkdir -p "$site/bdsf/arm_lib"
cp -r bdsf/* "$site/bdsf/"
cp LICENSE "$site/bdsf/LICENSE"
cp -L "$lib"/libboost_{python,numpy}310.so.1.74.0 "$lib"/libgfortran.so.5 "$site/bdsf/arm_lib/"
gfortran -fPIC -O2 -c src/minpack/*.f src/port3/*.f -fallow-argument-mismatch
cat > files <<'EOF'
Fitter_dn2g.cc
Fitter_dnsg.cc
Fitter_lmder.cc
MGFunction1.cc
MGFunction2.cc
cbdsm_main.cc
stat.cc
num_util/num_util.cpp
EOF
sed 's|^|src/c++/|' files | xargs -n1 -P2 g++ -O2 -fPIC -DNPY_NO_DEPRECATED_API=NPY_1_7_API_VERSION -Isrc/c++ -c
g++ -shared *.o -L"$lib" -Wl,-rpath,'$ORIGIN/arm_lib' -l:libboost_numpy310.so.1.74.0 -l:libboost_python310.so.1.74.0 -l:libgfortran.so.5 -o "$site/bdsf/_cbdsm.so"
gcc -shared -O2 -fPIC -Inatgrid/Include natgrid/Src/{natgrid,natgridd,natgridmodule,natgrids,nncrunch,nncrunchd,nncrunchs,nnerror,nnuser,nnuserd,nnusers}.c -o "$site/bdsf/nat/natgridmodule.so" -lm
python -m numpy.f2py -m _pytesselate -c src/fortran/pytess_roundness.f src/fortran/pytess_simple.f src/fortran/constants.h
cp _pytesselate*.so "$site/bdsf/"
cd "$D"
python -c 'import bdsf;print(bdsf.__version__)'
