# 星巡者·星枢 卸载程序模板（安装时由安装向导以 UTF-8 BOM 写入安装目录，并登记到“已安装的应用”）
param([switch]$Quiet)

trap {
    $msg = "卸载过程中出错：`n$($_.Exception.Message)"
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show($msg, '卸载 星巡者·星枢', 'OK', 'Error') | Out-Null
    } catch {
        try { Write-Output $msg } catch {}
    }
    exit 1
}

$ErrorActionPreference = 'Stop'
# 当前目录先移出安装目录：若从安装目录启动，目录被占用会导致自身无法删除。
try { Set-Location -LiteralPath $env:TEMP } catch {}
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$install = $PSScriptRoot
$configDir = Join-Path $env:LOCALAPPDATA 'StarHelm'
$appName = '星巡者·星枢'
$regKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\SCStarHelm'

function Remove-AppShortcuts {
    $links = @(
        (Join-Path ([Environment]::GetFolderPath('Desktop')) "星巡者·星枢.lnk"),
        (Join-Path ([Environment]::GetFolderPath('Desktop')) "星枢.lnk"),
        (Join-Path $env:USERPROFILE "Desktop\星巡者·星枢.lnk"),
        (Join-Path $env:USERPROFILE "Desktop\星枢.lnk"),
        (Join-Path ([Environment]::GetFolderPath('Programs')) "星巡者·星枢.lnk"),
        (Join-Path ([Environment]::GetFolderPath('Programs')) "星巡者·星枢\星巡者·星枢.lnk"),
        (Join-Path ([Environment]::GetFolderPath('Programs')) "卸载 星巡者·星枢.lnk"),
        (Join-Path ([Environment]::GetFolderPath('Programs')) "星枢.lnk")
    )
    foreach ($l in $links) {
        if (Test-Path -LiteralPath $l) {
            try { Remove-Item -LiteralPath $l -Force } catch {}
        }
    }
    $folder = Join-Path ([Environment]::GetFolderPath('Programs')) '星巡者·星枢'
    if (Test-Path -LiteralPath $folder) {
        try {
            $rest = Get-ChildItem -LiteralPath $folder -Force
            if (-not $rest -or $rest.Count -eq 0) { Remove-Item -LiteralPath $folder -Force }
        } catch {}
    }
}

function Stop-RunningApp {
    try {
        Get-Process -ErrorAction SilentlyContinue | Where-Object {
            $_.Path -and $_.Path.StartsWith($install, [StringComparison]::OrdinalIgnoreCase)
        } | ForEach-Object { try { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue } catch {} }
    } catch {}
}

if (-not $Quiet) {
    # 自绘确认对话框
    $form = New-Object System.Windows.Forms.Form
    $form.Text = '卸载 星巡者·星枢'
    $form.ClientSize = New-Object System.Drawing.Size(460, 236)
    $form.StartPosition = 'CenterScreen'
    $form.TopMost = $true
    $form.ShowInTaskbar = $true
    $form.FormBorderStyle = 'FixedDialog'
    $form.MaximizeBox = $false
    $form.MinimizeBox = $false
    $form.BackColor = [System.Drawing.Color]::FromArgb(11, 28, 41)
    $form.ForeColor = [System.Drawing.Color]::FromArgb(220, 235, 242)
    $form.Font = New-Object System.Drawing.Font('Microsoft YaHei UI', 9.5)

    $title = New-Object System.Windows.Forms.Label
    $title.Text = '卸载 星巡者·星枢'
    $title.Font = New-Object System.Drawing.Font('Microsoft YaHei UI', 15, [System.Drawing.FontStyle]::Bold)
    $title.ForeColor = [System.Drawing.Color]::FromArgb(245, 239, 224)
    $title.Location = New-Object System.Drawing.Point(24, 20)
    $title.Size = New-Object System.Drawing.Size(410, 36)
    $form.Controls.Add($title)

    $body = New-Object System.Windows.Forms.Label
    $body.Text = "将从本机移除《星巡者·星枢 —— 星际公民实时遥测驾驶舱》及其快捷方式。`n`n安装位置：$install`n`n确定要继续吗？"
    $body.Location = New-Object System.Drawing.Point(24, 64)
    $body.Size = New-Object System.Drawing.Size(412, 78)
    $body.ForeColor = [System.Drawing.Color]::FromArgb(159, 187, 201)
    $form.Controls.Add($body)

    $chk = New-Object System.Windows.Forms.CheckBox
    $chk.Text = '同时删除本地配置（连接设置与已保存的口令）'
    $chk.Checked = $true
    $chk.Location = New-Object System.Drawing.Point(24, 150)
    $chk.Size = New-Object System.Drawing.Size(412, 24)
    $chk.ForeColor = [System.Drawing.Color]::FromArgb(159, 187, 201)
    $form.Controls.Add($chk)

    $btnOk = New-Object System.Windows.Forms.Button
    $btnOk.Text = '卸载'
    $btnOk.Location = New-Object System.Drawing.Point(250, 186)
    $btnOk.Size = New-Object System.Drawing.Size(92, 32)
    $btnOk.DialogResult = [System.Windows.Forms.DialogResult]::OK
    $btnOk.BackColor = [System.Drawing.Color]::FromArgb(232, 56, 40)
    $btnOk.ForeColor = [System.Drawing.Color]::White
    $btnOk.FlatStyle = 'Flat'
    $form.Controls.Add($btnOk)

    $btnCancel = New-Object System.Windows.Forms.Button
    $btnCancel.Text = '取消'
    $btnCancel.Location = New-Object System.Drawing.Point(350, 186)
    $btnCancel.Size = New-Object System.Drawing.Size(88, 32)
    $btnCancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
    $btnCancel.FlatStyle = 'Flat'
    $form.Controls.Add($btnCancel)

    $form.AcceptButton = $btnOk
    $form.CancelButton = $btnCancel
    $form.Add_Shown({
        try { $form.Activate(); $form.TopMost = $true; $form.BringToFront() } catch {}
    })
    $res = $form.ShowDialog()
    if ($res -ne [System.Windows.Forms.DialogResult]::OK) { exit 0 }
    $dropConfig = $chk.Checked
} else {
    $dropConfig = $true
}

Stop-RunningApp
Remove-AppShortcuts
try { Remove-Item -LiteralPath $regKey -Recurse -Force -ErrorAction SilentlyContinue } catch {}
if ($dropConfig -and (Test-Path -LiteralPath $configDir)) {
    try { Remove-Item -LiteralPath $configDir -Recurse -Force -ErrorAction SilentlyContinue } catch {}
}

# 删除安装目录（脚本本身已加载进内存，可随目录一起删除）
$left = $true
for ($i = 0; $i -lt 8; $i++) {
    try {
        if (Test-Path -LiteralPath $install) {
            Remove-Item -LiteralPath $install -Recurse -Force -ErrorAction Stop
        }
        $left = $false
        break
    } catch {
        Start-Sleep -Milliseconds 400
    }
}

if (-not $Quiet) {
    if ($left) {
        [System.Windows.Forms.MessageBox]::Show("部分文件未能删除（可能仍在被占用）。`n请重启后再运行卸载，或手动删除：`n$install", '卸载 星巡者·星枢', 'OK', 'Warning') | Out-Null
    } else {
        [System.Windows.Forms.MessageBox]::Show('星巡者·星枢已从本机卸载。', '卸载 星巡者·星枢', 'OK', 'Information') | Out-Null
    }
}
