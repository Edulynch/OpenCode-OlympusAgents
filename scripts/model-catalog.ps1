# Read the same validated per-user data as the CLI without a network dependency.
$script:OlympusModelsCatalog = $null

function Assert-OlympusPreviousProfile([System.Collections.IDictionary]$Config, [string[]]$Roles) {
    if (-not $Config.Contains('previous_profile')) { return }
    $team = $Config['previous_profile']
    if ($team -isnot [System.Collections.IDictionary] -or $team.Count -ne $Roles.Count) {
        Fail 'USER_CONFIG_INVALID' 'Previous profile must cover all OpenCode roles.'
    }
    foreach ($role in $Roles) {
        $pair = $team[$role]
        if ($pair -isnot [System.Collections.IDictionary] -or $pair.Count -ne 2) {
            Fail 'USER_CONFIG_INVALID' "Invalid previous profile for $role."
        }
        foreach ($key in 'model', 'effort') {
            if ($pair[$key] -isnot [string] -or -not $pair[$key] -or $pair[$key] -match '[\p{C}\p{Zl}\p{Zp}]') {
                Fail 'USER_CONFIG_INVALID' "Invalid previous profile for $role."
            }
        }
    }
}

function Get-OlympusModelsCatalog([string]$SourceRoot) {
    if ($null -ne $script:OlympusModelsCatalog) { return ,$script:OlympusModelsCatalog }
    $bundledPath = Join-Path $SourceRoot 'olympus/core/models-dev.json'
    if (-not (Test-Path -LiteralPath $bundledPath -PathType Leaf)) { Fail 'SOURCE_FILE_MISSING' 'The offline Models.dev catalog is missing.' }
    try { $bundled = [IO.File]::ReadAllText($bundledPath) | ConvertFrom-Json -AsHashtable -Depth 30 -ErrorAction Stop }
    catch { Fail 'SOURCE_INVALID' 'The offline Models.dev catalog is invalid JSON.' }
    $script:OlympusModelsCatalog = $bundled
    # Same profile selection as user_config.config_path() in the Windows CLI.
    try {
        $configRoot = if ($env:OLYMPUS_CONFIG_FILE) {
            if (-not [IO.Path]::IsPathFullyQualified($env:OLYMPUS_CONFIG_FILE)) { throw 'Invalid config file path' }
            [IO.Path]::GetDirectoryName($env:OLYMPUS_CONFIG_FILE)
        } elseif ($env:OLYMPUS_CONFIG_HOME) { $env:OLYMPUS_CONFIG_HOME }
        else {
            $appData = if ($env:APPDATA) { $env:APPDATA } else { [Environment]::GetFolderPath([Environment+SpecialFolder]::ApplicationData) }
            Join-Path $appData 'Olympus'
        }
        if (-not [IO.Path]::IsPathFullyQualified($configRoot)) { throw 'Invalid config directory' }
        $cachePath = Join-Path $configRoot 'models-dev-cache.json'
        if ((Test-Path -LiteralPath $cachePath -PathType Leaf) -and (Get-Item -LiteralPath $cachePath).Length -le 32MB) {
            $raw = [IO.File]::ReadAllText($cachePath)
            $cache = $raw | ConvertFrom-Json -AsHashtable -Depth 30 -ErrorAction Stop
            # Read the original timestamp so ConvertFrom-Json cannot silently convert its offset.
            $document = [System.Text.Json.JsonDocument]::Parse($raw)
            try {
                $timestamp = $document.RootElement.GetProperty('captured_utc').GetString()
                if (@($document.RootElement.EnumerateObject()).Count -ne $cache.Count) { throw 'Duplicate catalog field' }
                $jsonModels = $document.RootElement.GetProperty('models')
                if (@($jsonModels.EnumerateObject()).Count -ne $cache.models.Count) { throw 'Duplicate model identity' }
                foreach ($entry in $jsonModels.EnumerateObject()) {
                    if (@($entry.Value.EnumerateObject()).Count -ne $cache.models[$entry.Name].Count) {
                        throw 'Duplicate model field'
                    }
                }
            } finally { $document.Dispose() }
            $captured = [DateTimeOffset]::Parse($timestamp, [Globalization.CultureInfo]::InvariantCulture)
            if (($cache.schema_version -isnot [int] -and $cache.schema_version -isnot [long]) -or $cache.schema_version -ne 1 -or $cache.source -cne 'https://models.dev/api.json' -or
                $cache.source_sha256 -isnot [string] -or $cache.source_sha256 -cnotmatch '^[0-9a-f]{64}$' -or $captured.Offset -ne [TimeSpan]::Zero -or
                $captured -gt [DateTimeOffset]::UtcNow -or
                $cache.models -isnot [System.Collections.IDictionary] -or $cache.models.Count -eq 0 -or
                ($cache.model_count -isnot [int] -and $cache.model_count -isnot [long]) -or $cache.model_count -ne $cache.models.Count) { throw 'Invalid cached catalog' }
            foreach ($key in $cache.models.Keys) {
                $model = $cache.models[$key]
                if (-not $key -or $key -match '[\x00-\x1f\x7f-\x9f]' -or
                    $model -isnot [System.Collections.IDictionary] -or
                    $model.reasoning -isnot [bool] -or $model.tool_call -isnot [bool] -or
                    $model.efforts -isnot [System.Collections.IList]) { throw 'Invalid cached model' }
                $efforts = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
                foreach ($effort in $model.efforts) {
                    if ($effort -isnot [string] -or -not $effort -or -not $efforts.Add($effort)) { throw 'Invalid cached effort' }
                }
            }
            $script:OlympusModelsCatalog = $cache
        }
    } catch {
        # A missing, unusable or malformed cache is never an installation blocker.
    }
    # Mirror models_catalog.py for OpenCode variants, without writing to the cache.
    foreach ($id in @('openai/gpt-6.3-astra', 'openai/gpt-6.3-astra-fast')) {
        $entry = $script:OlympusModelsCatalog.models[$id]
        if ($null -ne $entry -and 'persistent' -cnotin $entry.efforts) {
            $entry.efforts = @($entry.efforts) + 'persistent'
        }
    }
    return ,$script:OlympusModelsCatalog
}
