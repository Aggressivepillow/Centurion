#!/usr/bin/env bash
# Exact upstream release tarball, native MSVC x64; no third-party RLGL downloads.
set -euo pipefail
cd "$(cygpath "$GITHUB_WORKSPACE")/libffi-rebuild"
root="$PWD"
cd libffi-3.8.3
# Cygwin's link.exe must not shadow the Visual C++ linker.
vc="$(cygpath "$VCToolsInstallDir")/bin/Hostx64/x64"
export PATH="$vc:$PATH"
test -f "$vc/cl.exe"
test -f "$vc/link.exe"
test -f "$vc/ml64.exe"
find . -type f \( -name '*.sh' -o -name configure -o -name config.guess -o -name config.sub -o -name install-sh -o -name missing -o -name compile -o -name depcomp -o -name ltmain.sh -o -name ar-lib \) -exec chmod +x {} +
ci="$(cygpath "$GITHUB_WORKSPACE")/libffi-upstream-ci/.ci"
# The distribution tarball need not include upstream CI helper files.
# The companion checkout is pinned and validated before this script runs.
arwrapper="$ci/ar-lib"
test -f "$arwrapper"
test -f "$ci/site.exp"
chmod +x "$arwrapper"
{
  uname -a
  cygcheck -c
  printf 'MSVC compiler, linker, assembler identities\n'
  sha256sum "$vc/cl.exe" "$vc/link.exe" "$vc/ml64.exe"
  printf 'VC tools version: %s\n' "$VCToolsVersion"
  make --version
  command -v cl
  command -v link
  sha256sum "$arwrapper" "$ci/site.exp"
} > "$root/toolchain.txt"
./configure --enable-shared --build=x86_64-w64-mingw32 --host=x86_64-w64-mingw32 \
  --disable-docs CC="$PWD/msvcc.sh -m64" CXX="$PWD/msvcc.sh -m64" \
  LD=link LDFLAGS=-no-undefined CPP='cl -nologo -EP' CXXCPP='cl -nologo -EP' \
  CPPFLAGS='-DFFI_BUILDING_DLL -DUSE_STATIC_RTL' CFLAGS='-DFFI_BUILDING_DLL -DUSE_STATIC_RTL' \
  AR="$arwrapper lib" NM='dumpbin -symbols' STRIP=: 2>&1 | tee "$root/configure.log"
make -j2 2>&1 | tee "$root/build.log"
mapfile -t dlls < <(find . -type f -path '*/.libs/libffi-8.dll')
test "${#dlls[@]}" -eq 1
cp "${dlls[0]}" "$root/libffi-8.dll"
# Match upstream testsuite setup. Require the actual make check exit status.
cp "${dlls[0]}" x86_64-w64-mingw32/testsuite/
TERM=none DEJAGNU="$ci/site.exp" BOARDSDIR="$ci" GCC_COLORS= make check 2>&1 | tee "$root/check.log"
# Check the summary explicitly: do not pass on a silent or empty suite.
mapfile -t summaries < <(find . -name libffi.sum -type f)
test "${#summaries[@]}" -eq 1
cp "${summaries[0]}" "$root/upstream-tests.sum"
grep -Eq '^# of expected passes[[:space:]]+[1-9][0-9]*' "$root/upstream-tests.sum"
if grep -Eq '^# of (unexpected failures|unexpected successes|unresolved testcases)[[:space:]]+[1-9][0-9]*' "$root/upstream-tests.sum"; then exit 1; fi
printf 'Passed upstream test gate\n' > "$root/source-build-tests-passed"
