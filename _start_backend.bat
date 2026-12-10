@echo off
setlocal
cd /d "%~dp0easy-stock-server"

rem ============================================================
rem  EasyStock backend launcher - portable dependency resolution
rem  Priority: external env var > auto detect > fallback default
rem
rem  Override from outside (before calling the top-level launcher):
rem    set "JAVA_HOME=C:\Java\jdk-17"
rem    set "MVN=C:\Java\apache-maven-3.9.6\bin\mvn.cmd"
rem    set "M2REPO=C:\Users\you\.m2\repository"
rem
rem  Keep every message pure ASCII: Chinese text garbles in cmd.
rem ============================================================

if not defined JAVA_HOME (
  for /f "delims=" %%I in ('where java 2^>nul') do if not defined JAVA_HOME (
    for %%J in ("%%I\..\..") do set "JAVA_HOME=%%~fJ"
  )
)
if not defined JAVA_HOME set "JAVA_HOME=D:\dev\jdk-17.0.20.1+1"

if not defined MVN (
  for /f "delims=" %%I in ('where mvn.cmd 2^>nul') do if not defined MVN set "MVN=%%I"
)
if not defined MVN (
  for /f "delims=" %%I in ('where mvn 2^>nul') do if not defined MVN set "MVN=%%I"
)
if not defined MVN set "MVN=D:\dev\apache-maven-3.9.16\bin\mvn.cmd"

rem ---- Pick a repo that actually has the project's parent POM ----
rem A repo DIRECTORY can exist but be incomplete (e.g. a stale USERPROFILE
rem .m2). With -o (offline, deliberate for classroom demo) Maven cannot
rem download what is missing and fails with "Non-resolvable parent POM".
rem So auto-detect only accepts a repo containing the frozen parent POM
rem (spring-boot-starter-parent 3.2.5, see easy-stock-server/pom.xml).
rem External M2REPO still wins: we never override what the user set.
set "ES_PARENT_POM=org\springframework\boot\spring-boot-starter-parent\3.2.5\spring-boot-starter-parent-3.2.5.pom"
if not defined M2REPO (
  if exist "%USERPROFILE%\.m2\repository\%ES_PARENT_POM%" set "M2REPO=%USERPROFILE%\.m2\repository"
)
if not defined M2REPO (
  if exist "%USERPROFILE%\.m2\repository" echo [WARN] USERPROFILE .m2 lacks the Spring Boot parent POM, skipping it.
)
if not defined M2REPO (
  if exist "D:\dev\maven-repo\%ES_PARENT_POM%" set "M2REPO=D:\dev\maven-repo"
)
if not defined M2REPO set "M2REPO=D:\dev\maven-repo"

rem ---- Fail fast: check all three, print one readable hint per item ----
set "ES_MISSING="
if not exist "%JAVA_HOME%\bin\java.exe" (
  echo [ERROR] JDK not found. JAVA_HOME="%JAVA_HOME%"
  echo         Expected a JDK 17 folder containing bin\java.exe.
  echo         Fix: set "JAVA_HOME=C:\Java\jdk-17" and start again.
  set "ES_MISSING=1"
)
if not exist "%MVN%" (
  echo [ERROR] Maven not found. MVN="%MVN%"
  echo         Expected the full path of mvn.cmd.
  echo         Fix: set "MVN=C:\Java\apache-maven-3.9.6\bin\mvn.cmd" and start again.
  set "ES_MISSING=1"
)
if not exist "%M2REPO%\" (
  echo [ERROR] Maven local repository not found. M2REPO="%M2REPO%"
  echo         Expected an existing directory with downloaded dependencies.
  echo         Fix: set "M2REPO=C:\Users\you\.m2\repository" and start again.
  set "ES_MISSING=1"
) else (
  if not exist "%M2REPO%\%ES_PARENT_POM%" (
    echo [WARN] M2REPO has no Spring Boot 3.2.5 parent POM: M2REPO="%M2REPO%"
    echo        Offline mode cannot download missing artifacts, so the build may fail.
    echo        Fix: set M2REPO to a complete local repository, or run Maven once online.
  )
)
if defined ES_MISSING (
  echo [ABORT] Dependency check failed. No service was started.
  exit /b 1
)

echo Starting Spring Boot on port 8080 ...
echo   JAVA_HOME = %JAVA_HOME%
echo   MVN       = %MVN%
echo   M2REPO    = %M2REPO%
echo.

"%MVN%" -o -Dmaven.repo.local="%M2REPO%" spring-boot:run
