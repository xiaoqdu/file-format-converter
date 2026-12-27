param([string]$Src, [string]$Dst)
# JPEG XR 编码：Windows 自带的 WPF WmpBitmapEncoder 即 JPEG XR 编码器
# ImageMagick 的 jxr 依赖 JXREncApp.exe（jxrlib，本机没有），这里用系统组件代替
Add-Type -AssemblyName PresentationCore
$img = [System.Windows.Media.Imaging.BitmapFrame]::Create([Uri]$Src)
$enc = New-Object System.Windows.Media.Imaging.WmpBitmapEncoder
$enc.Frames.Add($img)
$fs = [System.IO.File]::Create($Dst)
try { $enc.Save($fs) } finally { $fs.Close() }
