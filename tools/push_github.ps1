<#
轻记 · 一键推到 GitHub

用法（管理员/普通 PowerShell 都可）：
    powershell -ExecutionPolicy Bypass -File tools\push_github.ps1 -Token ghp_xxxxxxxx

可选参数：
    -Repo qingji      仓库名（默认 qingji，不存在会自动创建）
    -Branch main      分支名（默认 main）
    -Private          建成私有仓库

Token 需要 repo 权限（创建仓库 + 推送）。脚本不会把 Token 写进任何文件：
推送完成后远程地址会被还原成不带凭据的 https 地址。
#>
param(
    [Parameter(Mandatory = $true)][string]$Token,
    [string]$Repo = "qingji",
    [string]$Branch = "main",
    [switch]$Private
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root

$headers = @{
    Authorization        = "Bearer $Token"
    Accept               = "application/vnd.github+json"
    "User-Agent"         = "qingji-release"
    "X-GitHub-Api-Version" = "2022-11-28"
}

Write-Host "== 1/4 校验 Token ==" -ForegroundColor Cyan
$me = Invoke-RestMethod -Headers $headers -Uri "https://api.github.com/user"
$full = "$($me.login)/$Repo"
Write-Host "   账号：$($me.login)   目标仓库：$full"

Write-Host "== 2/4 确认/创建仓库 ==" -ForegroundColor Cyan
try {
    Invoke-RestMethod -Headers $headers -Uri "https://api.github.com/repos/$full" | Out-Null
    Write-Host "   仓库已存在"
} catch {
    $body = @{
        name        = $Repo
        private     = [bool]$Private
        description = "轻记 · 把要做的事轻轻放下（v3.1）"
    } | ConvertTo-Json
    Invoke-RestMethod -Headers $headers -Method Post -Uri "https://api.github.com/user/repos" `
        -ContentType "application/json" -Body ([Text.Encoding]::UTF8.GetBytes($body)) | Out-Null
    Write-Host "   已创建仓库 $full"
}

Write-Host "== 3/4 推送 ==" -ForegroundColor Cyan
$existing = git remote 2>$null
if ($existing -contains "origin") { git remote remove origin | Out-Null }
git remote add origin "https://$($me.login):$Token@github.com/$full.git"
git branch -M $Branch
git push -u origin $Branch
if ($LASTEXITCODE -ne 0) { throw "push 失败（检查 Token 权限 / 网络）" }

Write-Host "== 4/4 还原远程地址（去掉凭据）==" -ForegroundColor Cyan
git remote set-url origin "https://github.com/$full.git"
Pop-Location

Write-Host ""
Write-Host "完成：https://github.com/$full" -ForegroundColor Green
