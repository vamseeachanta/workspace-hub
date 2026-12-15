# machine-identity.ps1 - off-repo machine identity, shared by the Windows scripts.
# Mirrors scripts/readiness/lib/machine-identity.sh; the contract test in
# tests/readiness/test_collect_equality.py asserts the two sets stay identical.
$KnownMachineLabels = @("dev-primary", "dev-secondary", "macbook-portable", "ace-win-1", "ace-win-2")

function Get-MachineIdentityFromFile {
    param([Parameter(Mandatory=$true)][string]$HostName)
    # #3571: off-repo identity file for boxes whose hostname must not enter the
    # public host map. Consulted ONLY after the hardcoded map fails (a stale copied
    # file can never override a mapped host); malformed/foreign files throw -
    # never fall through. Diagnostics omit hostname values (logs may be tracked).
    $path = if ($env:WORKSPACE_HUB_MACHINE_IDENTITY) { $env:WORKSPACE_HUB_MACHINE_IDENTITY }
            else { Join-Path $env:USERPROFILE ".config\workspace-hub\machine-identity.yaml" }
    if (-not (Test-Path $path)) { return $null }
    $get = {
        param($key)
        $line = Get-Content $path | Where-Object { $_ -match "^$key\s*:" } | Select-Object -First 1
        if ($null -eq $line) { return "" }
        return ($line -replace "^$key\s*:\s*", "").Trim().Trim('"')
    }
    $machine = & $get "machine"
    if ([string]::IsNullOrWhiteSpace($machine)) {
        throw "machine-identity: $path lacks the required 'machine:' key"
    }
    if ($KnownMachineLabels -notcontains $machine) {
        throw "machine-identity: label in $path is not one of: $($KnownMachineLabels -join ' ')"
    }
    $expected = & $get "expected_hostname"
    if (-not [string]::IsNullOrWhiteSpace($expected) -and
        $expected.ToLowerInvariant() -ne $HostName.ToLowerInvariant()) {
        throw "machine-identity: expected_hostname in $path does not match this box - refusing a copied identity file"
    }
    return $machine
}
