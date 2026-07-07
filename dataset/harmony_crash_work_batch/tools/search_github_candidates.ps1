param(
  [string]$OutDir = "E:\CodeE\vibe51\home\harmony_crash_work_batch3\logs",
  [int]$PerPage = 30
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$headers = @{
  "User-Agent" = "codex-harmony-crash-miner"
}

function Search-GitHubRepositories {
  param([string]$Query, [int]$PerPage)
  $url = "https://api.github.com/search/repositories?q=$([uri]::EscapeDataString($Query))&sort=stars&order=desc&per_page=$PerPage"
  $resp = Invoke-RestMethod -Uri $url -Headers $headers -TimeoutSec 45
  foreach ($item in $resp.items) {
    [PSCustomObject]@{
      kind = "repository"
      query = $Query
      full_name = $item.full_name
      stars = $item.stargazers_count
      url = $item.html_url
      description = $item.description
      language = $item.language
      updated_at = $item.updated_at
      pushed_at = $item.pushed_at
    }
  }
}

function Search-GitHubIssues {
  param([string]$Query, [int]$PerPage)
  $url = "https://api.github.com/search/issues?q=$([uri]::EscapeDataString($Query))&sort=updated&order=desc&per_page=$PerPage"
  $resp = Invoke-RestMethod -Uri $url -Headers $headers -TimeoutSec 45
  foreach ($item in $resp.items) {
    $repo = ($item.repository_url -replace "^https://api.github.com/repos/", "")
    [PSCustomObject]@{
      kind = "issue_or_pr"
      query = $Query
      repo = $repo
      number = $item.number
      title = $item.title
      state = $item.state
      url = $item.html_url
      created_at = $item.created_at
      updated_at = $item.updated_at
      labels = (($item.labels | ForEach-Object { $_.name }) -join ";")
      is_pr = [bool]$item.pull_request
    }
  }
}

$repoQueries = @(
  "harmonyos-next stars:>20",
  "HarmonyOS NEXT app stars:>20",
  "OpenHarmony app stars:>20",
  "language:ArkTS HarmonyOS stars:>10",
  "HarmonyOS hap stars:>20"
)

$issueQueries = @(
  '"HarmonyOS NEXT" "闪退" is:closed',
  '"HarmonyOS NEXT" "崩溃" is:closed',
  '"HarmonyOS NEXT" "fix crash" is:closed',
  '"HarmonyOS" "修复闪退" is:closed',
  '"OpenHarmony" "修复崩溃" is:closed',
  '"HarmonyOS" "crash" "fixed" is:closed',
  '"HarmonyOS NEXT" "HAP" "闪退" is:closed'
)

$repoResults = foreach ($q in $repoQueries) {
  try { Search-GitHubRepositories -Query $q -PerPage $PerPage } catch { [PSCustomObject]@{ kind="repository_error"; query=$q; error=$_.Exception.Message } }
  Start-Sleep -Seconds 2
}

$issueResults = foreach ($q in $issueQueries) {
  try { Search-GitHubIssues -Query $q -PerPage $PerPage } catch { [PSCustomObject]@{ kind="issue_error"; query=$q; error=$_.Exception.Message } }
  Start-Sleep -Seconds 2
}

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$repoPath = Join-Path $OutDir "github_repo_search_$timestamp.json"
$issuePath = Join-Path $OutDir "github_issue_search_$timestamp.json"
$repoCsvPath = Join-Path $OutDir "github_repo_search_$timestamp.csv"
$issueCsvPath = Join-Path $OutDir "github_issue_search_$timestamp.csv"

$repoResults | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 $repoPath
$issueResults | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 $issuePath
$repoResults | Export-Csv -NoTypeInformation -Encoding UTF8 $repoCsvPath
$issueResults | Export-Csv -NoTypeInformation -Encoding UTF8 $issueCsvPath

[PSCustomObject]@{
  repo_json = $repoPath
  issue_json = $issuePath
  repo_csv = $repoCsvPath
  issue_csv = $issueCsvPath
  repo_count = @($repoResults | Where-Object { $_.kind -eq "repository" }).Count
  issue_count = @($issueResults | Where-Object { $_.kind -eq "issue_or_pr" }).Count
}
