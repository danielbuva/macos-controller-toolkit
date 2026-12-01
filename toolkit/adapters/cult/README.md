# Cult of the Lamb compatibility investigation

The historical patch combined a Rewired hardware database edit, backend selection, two managed controller-ownership corrections and a native launcher. The launcher configured SDL device enumeration for this process, then started the original Unity executable under a second filename. The helper also used a locally installed Homebrew SDL2 compatibility library and a global raw-controller backend setting.

The Steam installation log puts the original testing period on build 22885603. Build 25223484 identifies itself as version 1.5.26.1056. Four updated files in the local copy, including the current executable, had SHA-1 digests present in that build’s cached depot manifest.

## Two failures found in an offline replay

1. The original verifier collected two expected branch operand offsets in method order, then compared them with actual differences in file order. The newer assembly lays out the controller methods in the opposite order. Sorting the expected offsets in a disposable copy of the verifier confirmed exactly two operand changes. Reopening the file confirmed both expected branch targets. The output data files changed only object 201 of 371 in the shared asset and object 114 of 160 in the level.
2. A previous patch had left a `.unity` executable beside Steam’s updated executable. Both had the expected filename for their old role. The historical builder preferred the sidecar when present. Its generated launch target therefore had the SHA-256 of the previous build, even while building data and controller code for the new one.

A successful data build leaves the second failure undetected. The release registry keeps installation closed. The [controller profiles](mapping.json) retain the historical device GUIDs and separate face-button assignments for future acceptance runs.

To qualify this build, reproduce an installation from a clean local app, establish the executable and SDL runtime provenance including architecture and dependencies, demonstrate the launcher selects the executable from the same Steam build, and exercise the controls with both players. Include solo/tutorial ownership, simultaneous movement, disconnect and reconnect, focus changes and restoration. Record whether the verified setup requires any system-wide preference. No live install or gameplay test was performed during the replay.
