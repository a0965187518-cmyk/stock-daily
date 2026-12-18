# 在 Windows 工作排程器建立兩個每日工作（週一到週五）：
#   StockDaily-AM  08:00  python tools\auto.py am
#   StockDaily-PM  14:40  python tools\auto.py pm
# 電腦當時關機或睡眠，開機後會補跑一次。台股休市日 auto.py 會自己跳過。
#
# 安裝：powershell -ExecutionPolicy Bypass -File tools\install_schedule.ps1
# 移除：powershell -ExecutionPolicy Bypass -File tools\install_schedule.ps1 -Remove
param([switch]$Remove, [string]$AmTime = "08:00", [string]$PmTime = "14:40")

$names = "StockDaily-AM", "StockDaily-PM"
if ($Remove) {
    foreach ($n in $names) { Unregister-ScheduledTask -TaskName $n -Confirm:$false -ErrorAction SilentlyContinue }
    Write-Output "已移除排程。"
    return
}

$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command python -ErrorAction Stop).Source
& $py -c "import zoneinfo; zoneinfo.ZoneInfo('Asia/Taipei')" 2>$null
if ($LASTEXITCODE -ne 0) { Write-Output "缺少時區資料，請先執行：pip install tzdata"; exit 1 }

$pyw = Join-Path (Split-Path $py) "pythonw.exe"
if (Test-Path $pyw) { $py = $pyw }   # 背景執行，不跳出黑色視窗

$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
$days = "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"

foreach ($job in @(@{Name = "StockDaily-AM"; Mode = "am"; Time = $AmTime }, @{Name = "StockDaily-PM"; Mode = "pm"; Time = $PmTime })) {
    $action = New-ScheduledTaskAction -Execute $py -Argument "`"$root\tools\auto.py`" $($job.Mode)" -WorkingDirectory $root
    $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At $job.Time
    Register-ScheduledTask -TaskName $job.Name -Action $action -Trigger $trigger -Settings $settings `
        -Description "股市新聞影響日報：自動更新股價、預測與對帳（$($job.Mode)）" -Force | Out-Null
    Write-Output "已建立 $($job.Name)：週一到週五 $($job.Time)"
}
Write-Output "執行紀錄在 $root\logs\。時間以這台電腦的時鐘為準，請確認系統時區是台北。"
