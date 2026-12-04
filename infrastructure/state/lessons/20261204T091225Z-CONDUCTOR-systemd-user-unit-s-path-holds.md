A systemd user unit's PATH holds no ~/.dotnet: shutil.which('dotnet') finds nothing there, and a fallback to the Windows dotnet.exe (runtime only, no SDK) answers msbuild with 'No .NET SDKs were found', a false red. Pick a dotnet that lists an SDK.
distinct: the ICU lesson is about installing a Linux SDK; this is a unit PATH falling back to a runtime-only Windows dotnet and reading as a red test
home: skills/rimworld-modding
