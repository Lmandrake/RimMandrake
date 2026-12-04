$src = @"
using System; using System.Runtime.InteropServices;
public static class KF { [DllImport("shell32.dll")] static extern int SHGetKnownFolderPath(ref Guid id, uint f, IntPtr t, out IntPtr p);
 public static string Get(string g){ Guid id=new Guid(g); IntPtr p; int hr=SHGetKnownFolderPath(ref id,0,IntPtr.Zero,out p); if(hr!=0) return "HR="+hr; string s=Marshal.PtrToStringUni(p); Marshal.FreeCoTaskMem(p); return s; } }
"@
Add-Type -TypeDefinition $src
"USERPROFILE=$env:USERPROFILE LOCALAPPDATA=$env:LOCALAPPDATA"
"LocalLow=" + [KF]::Get("A520A1A4-1780-4FF6-BD18-167343C5AF16")
"Profile=" + [KF]::Get("5E6C858F-0E22-4760-9AFE-EA3317B67173")
"DotNetUserProfile=" + [Environment]::GetFolderPath('UserProfile')
