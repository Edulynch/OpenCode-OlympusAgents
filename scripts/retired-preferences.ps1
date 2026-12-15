# Defaults from v0.12.10 are used only to validate partial, inactive preferences.
$script:RetiredRoleDefaults = @{
    argus = @('openai/gpt-6.2-sol', 'high')
    helios = @('openai/gpt-6.2-sol', 'high')
    nox = @('openai/gpt-6-luna', 'max')
    orin = @('openai/gpt-6-luna', 'max')
    thales = @('openai/gpt-6.2-sol', 'xhigh')
}

function Assert-OlympusRetiredPreference([string]$Role, [System.Collections.IDictionary]$Override, $Catalog) {
    $defaultModel, $defaultEffort = $script:RetiredRoleDefaults[$Role]
    $model = if ($Override.Contains('model')) { $Override['model'] } else { $defaultModel }
    $effort = if ($Override.Contains('effort')) { $Override['effort'] } else { $defaultEffort }
    if ($model -isnot [string] -or $model -cnotmatch '\A[A-Za-z0-9][A-Za-z0-9._:-]*/[A-Za-z0-9][A-Za-z0-9._:/-]*\z' -or
        $effort -isnot [string] -or $effort -cnotmatch '\A[A-Za-z][A-Za-z0-9_-]*\z') {
        throw "USER_CONFIG_INVALID: Invalid inactive Olympus override for '$Role'."
    }
    $info = $Catalog.models[$model]
    if ($null -ne $info -and ($info.tool_call -ne $true -or $info.reasoning -ne $true -or
        $effort -cnotin @($info.efforts))) {
        throw "USER_CONFIG_INVALID: Models.dev does not declare tool, reasoning, and '$effort' support for inactive role '$Role'."
    }
}
