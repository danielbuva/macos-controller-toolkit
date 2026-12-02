# Hacktag and the Pause button

On the Pro 3, the historical capture identifies the right bumper as physical button 8 and Start as 12. In Hacktag’s original files, Player 1 Pause is bound to `joystick 1 button 7`. Unity numbers joystick buttons from zero, so button 7 is the right bumper, and pressing it opened the pause menu.

## Tracing a button press

1. Unity stores a named input table in the serialized `globalgamemanagers` file. The adapter converts the two controller profiles from one-based physical numbers to Unity’s numbering. Player 1 Pause becomes `joystick 1 button 11`. The transformation retains unrelated named inputs and adds movement entries so the D-pad and left stick can both navigate.
2. Hacktag ships a second action table in a JSON TextAsset named `Inputs`. It uses `name` where the built-in table uses `m_Name`. The same transformation runs on both forms. A correction made only in the built-in table leaves the runtime definition stale.
3. The macOS input path reads named actions through managed `XInputInterface` and `InputInterface` methods. The historical debugging record describes a right-bumper Pause even after the on-disk mapping changed. The base class also consults the game’s built-in controller definitions. The adapter resolves five existing Unity APIs by owner, name and signature, then routes each matching reader in both classes directly to that API. The selected calls read axes, raw axes and held, pressed or released buttons. Replacing the prologue leaves the original method bodies and metadata in place.

## What changed on build 14962835

| File | Verified difference |
| --- | --- |
| `globalgamemanagers` | Object 2 changed among 18 objects. Reopening the file reproduced the expected input tree. |
| `resources.assets` | Object 240 changed among 463 objects. The saved JSON matched the intended action table. |
| `Managed/Assembly-CSharp.dll` | 44 differing bytes in a 3,470,848-byte assembly. All differences fall within ten seven-byte controller-reader prologues. |

The check compared the full object inventories and original object bodies. The managed verifier reopened the generated assembly, resolved both sides of the binding again, and compared every byte outside the named prologue spans. This gives an on-disk boundary for the managed change. It does not measure network or gameplay behavior.

On 1 December 2026, two builds from retained local originals produced identical outputs. The source file SHA-1 digests were corroborated against the locally cached Steam depot manifests for this build. All three output SHA-256 digests matched the final historical installed files. A second staged build took 5.23 seconds on arm64 macOS 26.6.2 with Python 3.14.8, UnityPy 1.25.2 and dnfile 0.18.0. This is one local build measurement. See [the recipe](data.json) for the complete SHA-256 pairs.

Use `controller-kit plan hacktag` on a recognized original installation to repeat the generation and digest checks. The generated test tables in [the adapter tests](../../../tests/test_hacktag_adapter.py) exercise both key conventions, the one-based conversion, D-pad duplicates and the managed boundary verifier without any game content. Live two-player acceptance still requires the game and both controllers.
