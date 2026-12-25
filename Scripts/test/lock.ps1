# Dot-source, then: Use-Engine { ... }. One Unreal at a time on this machine: every checkout that starts the game or a commandlet queues here.

# Other programs share this computer: start nothing heavy until there is room for it. Room means free memory and also what Windows may still
# promise (commit): big renders elsewhere have used that up while plenty looked free, and then every program that asks for more dies.
function Wait-Memory([double]$Need) {
  $until = (Get-Date).AddMinutes(45)
  while ($true) {
    $o = Get-CimInstance Win32_OperatingSystem
    $free = $o.FreePhysicalMemory / 1MB; $promise = $o.FreeVirtualMemory / 1MB
    if ($free -ge $Need -and $promise -ge $Need * 1.6) { return }
    if ((Get-Date) -gt $until) { throw ('Only {0:n1} GB of memory free ({1:n1} GB to promise) for 45 minutes, {2} needed. Close nothing; try again later.' -f $free, $promise, $Need) }
    Start-Sleep 10
  }
}

function Use-Engine([scriptblock]$Work) {
  $gate = New-Object Threading.Mutex($false, 'Global\HeroVerseEngine')
  try { $got = $gate.WaitOne(5400000) } catch [Threading.AbandonedMutexException] { $got = $true }
  if (!$got) { throw 'The engine queue did not move for 90 minutes.' }
  try { Wait-Memory 8; & $Work } finally { $gate.ReleaseMutex(); $gate.Dispose() }
}

# Two background Blenders at most: three of them and the game do not fit in memory together.
function Use-Blender([scriptblock]$Work) {
  $gate = New-Object Threading.Semaphore(2, 2, 'Global\HeroVerseBlender')
  if (!$gate.WaitOne(5400000)) { throw 'Blender queue is stuck.' }
  try { Wait-Memory 4; & $Work } finally { [void]$gate.Release(); $gate.Dispose() }
}