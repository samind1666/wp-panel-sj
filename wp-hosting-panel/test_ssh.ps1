$ErrorActionPreference = 'Continue'
$output = ssh -o ConnectTimeout=30 -o StrictHostKeyChecking=no root@23.95.222.219 "echo test" 2>&1
Write-Output $output