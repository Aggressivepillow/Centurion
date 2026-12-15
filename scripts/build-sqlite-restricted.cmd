@echo off
setlocal
if not "%GITHUB_ACTIONS%"=="true" exit /b 2
if not "%RUNNER_OS%"=="Windows" exit /b 2
if not exist "%PG_VCVARS%" exit /b 2
call "%PG_VCVARS%"
if errorlevel 1 exit /b 2
cl /nologo /LD /MD /O2 /GS /guard:cf /D NDEBUG "/DSQLITE_API=__declspec(dllexport)" /DSQLITE_THREADSAFE=1 /DSQLITE_DEFAULT_AUTOVACUUM=1 /DSQLITE_DEFAULT_RECURSIVE_TRIGGERS=1 /DSQLITE_ENABLE_FTS4 /DSQLITE_ENABLE_FTS5 /DSQLITE_ENABLE_RTREE /DSQLITE_ENABLE_MATH_FUNCTIONS /DSQLITE_DQS=0 /DSQLITE_MAX_MMAP_SIZE=0 /DSQLITE_MAX_TRIGGER_DEPTH=100 sqlite3.c /link /OUT:sqlite3.dll /DYNAMICBASE /NXCOMPAT /GUARD:CF
exit /b %errorlevel%
