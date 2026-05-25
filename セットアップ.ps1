$ErrorActionPreference = "Stop"
try {
    $here = Split-Path -Parent $MyInvocation.MyCommand.Path
    $desktop = [Environment]::GetFolderPath('Desktop')
    $WshShell = New-Object -ComObject WScript.Shell
    $shortcut = $WshShell.CreateShortcut("$desktop\商品検索.lnk")
    $shortcut.TargetPath = "$here\商品検索.html"
    $shortcut.IconLocation = "$here\商品検索.ico,0"
    $shortcut.Description = "商品検索アプリ"
    $shortcut.Save()
    Write-Host ""
    Write-Host "✅ ショートカットを作成しました" -ForegroundColor Green
    Write-Host "   場所: $desktop\商品検索.lnk" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "次のステップ:" -ForegroundColor Yellow
    Write-Host "  1. デスクトップを F5 で更新"
    Write-Host "  2. 青いアイコン「商品検索」をダブルクリック"
    Write-Host "  3. 商品マスタCSVをドラッグ&ドロップ"
    Write-Host ""
} catch {
    Write-Host ""
    Write-Host "❌ エラー: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ""
}
