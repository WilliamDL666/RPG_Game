# Dot-source, then: Use-Engine { ... }. One Unreal at a time on this machine: every checkout that starts the game or a commandlet queues here.
function Use-Engine([scriptblock]$Work) {
  $gate = New-Object Threading.Mutex($false, 'Global\HeroVerseEngine')
  try { $got = $gate.WaitOne(1500000) } catch [Threading.AbandonedMutexException] { $got = $true }
  if (!$got) { throw 'Another test session held the engine for 25 minutes.' }
  try { & $Work } finally { $gate.ReleaseMutex(); $gate.Dispose() }
}
