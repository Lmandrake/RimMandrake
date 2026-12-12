"""Actual shipped JSON method over IEEE regions and native threshold neighbors."""
from pathlib import Path
from decimal import Decimal
import json
import os
import struct
import subprocess
import tempfile
from xml.sax.saxutils import escape
HERE=Path(__file__).resolve().parent


def method(source):
    at=source.index('public static string Json(object value)');left=source.index('{',at);depth=1;end=left+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[at:end]


def main():
    cases=worst=0;first=None
    with tempfile.TemporaryDirectory(prefix='observation-json-') as directory:
        p=Path(directory);native=method((HERE/'Source/RM_StallFormsObservation.cs').read_text())
        (p/'NativeJson.cs').write_text('using System;using System.Collections;using System.Collections.Generic;using System.Globalization;namespace RimMandrake.LeaningScrub{public static class RM_StallFormsObservation{'+native+'}}')
        sources=[p/'NativeJson.cs',HERE/'Source/Kernel/RM_EconomyCaptureKernel.cs',HERE/'Source/SelfTest/ObservationJsonCheck/Program.cs']
        kernel=HERE/'Source/Kernel/RM_ObservationJsonKernel.cs'
        if kernel.exists():sources.append(kernel)
        items=''.join('<Compile Include="'+escape(str(source))+'"/>' for source in sources)
        (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+items+'</ItemGroup></Project>')
        output=p/'values.txt'
        subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet','--',str(output)],check=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
        for row in output.read_text().splitlines():
            fields=row.split('\t');kind=fields[0];cases+=1
            if kind=='number':
                expected=bytes.fromhex(fields[1]);actual=json.loads(fields[2])
                good=type(actual) in (int,float) and struct.pack('>d',float(actual))==expected
            elif kind=='exact':
                good=json.loads(fields[2],parse_int=Decimal,parse_float=Decimal)==Decimal(fields[1])
            elif kind=='refusal':good=fields[1]=='yes'
            else:
                value=json.loads(fields[1])
                good=value['bank']==struct.unpack('>f',bytes.fromhex('4081999a'))[0] and value['ready']<1 and value['flags']==[True,False,None,'quoted " native']
            if not good:
                worst+=1
                if first is None:first=row
    print('native JSON worst=%d altered/rejected finite or accepted nonfinite values; limit=0; cases=%d; first=%r'%(worst,cases,first))
    return int(worst!=0)


if __name__=='__main__':raise SystemExit(main())
