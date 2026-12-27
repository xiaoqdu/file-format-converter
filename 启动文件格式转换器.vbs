' 文件格式转换器 启动器（无控制台窗口）
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
here = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = here
exe = here & "\dist\文件格式转换器\文件格式转换器.exe"
If fso.FileExists(exe) Then
  sh.Run """" & exe & """", 1, False
Else
  py = here & "\.venv\Scripts\pythonw.exe"
  If Not fso.FileExists(py) Then py = here & "\.venv\Scripts\python.exe"
  sh.Run """" & py & """ """ & here & "\app\machine_app.py""", 0, False
End If