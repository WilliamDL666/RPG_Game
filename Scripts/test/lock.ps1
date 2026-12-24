# Dot-source, then: Use-Engine { ... }. One Unreal at a time on this machine: every checkout that starts the game or a commandlet queues here.
function Use-Engine([scriptblock]$Work) {
  $gate = New-Object Threading.Mutex($false, 'Global\HeroVerseEngine')
  try { $got = $gate.WaitOne(1500000) } catch [Threading.AbandonedMutexException] { $got = $true }
  if (!$got) { throw 'Another test session held the engine for 25 minutes.' }
  try { & $Work } finally { $gate.ReleaseMutex(); $gate.Dispose() }
}

# Two background Blenders at most: three of them and the game do not fit in memory together.
function Use-Blender([scriptblock]$Work) {
  $gate = New-Object Threading.Semaphore(2, 2, 'Global\HeroVerseBlender')
  if (!$gate.WaitOne(1500000)) { throw 'Blender queue is stuck.' }
  try { & $Work } finally { [void]$gate.Release(); $gate.Dispose() }
}
