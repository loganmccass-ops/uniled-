# 2.3.0 (patched fork of monty68/uniled 2.2.6)

Tested against Home Assistant 2026.12.4 with a simulated SP110E. Only the SP110E
(LED Hue) path is covered by tests; other controllers only had shared code fixed.

## Compatibility
- Removed `async_timeout` and the mired color temperature API (removed from Home Assistant)
- Replaced constants, device info and flow classes that are deprecated
- Config entry migration no longer writes to a read-only version

## Fixes
- A failed command no longer leaves the wrong state behind, which made retries do nothing
- Failed commands now show an error instead of failing silently
- A failed notification subscription no longer leaves a connection that times out for ever
- Reconnects no longer reuse a stale characteristic or a missing device callback
- `uniled.set_state`: `power` was always rejected, and `transition` could deadlock
- Turning "Loop Effects" off before it was ever turned on
- Unplugged lights no longer log an error on every poll
- Renaming the entry no longer drops the connection

## New
- Color picker stays available while a pattern runs, and picking a color stops the pattern
- Home Assistant scenes restore patterns
- "Auto Cycle FX's" can be selected from the effect list
- Effect and speed can be set together
- "Bluetooth connection" switch: turn off to use the phone app, on to take the lights back
- Setup asks which controller you have when several look identical
- Downloadable diagnostics
